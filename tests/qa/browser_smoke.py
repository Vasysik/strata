"""Actual browser execution; failures propagate after evidence capture."""
import argparse
import json
import math
import os
import platform
import statistics
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
INIT = """
window.qaFrames = [];
window.qaRecord = false;
let prev;
function qaTick(t) {
  if(window.qaRecord && prev !== undefined && qaFrames.length < 20000)
    qaFrames.push(t-prev);
  prev = t;
  requestAnimationFrame(qaTick);
}
requestAnimationFrame(qaTick);
"""
CPU = """
const orig = HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext = function(kind,...args) {
  return kind === 'webgl2' ? null : orig.call(this,kind,...args);
};
"""
def run(engine, mode, out, url):
    out.mkdir(parents=True, exist_ok=True)
    evidence = {"browser": engine, "mode": mode, "host": platform.platform(),
                "machine": platform.machine(), "logical_cpus": os.cpu_count(),
                "seed": "0x5a17a202", "world": "strata-5a17a202-v1",
                "viewport": [640,360], "status": "failed", "errors": [],
                "peak_rss_bytes": None, "peak_js_heap_bytes": None,
                "generation_ms": None, "bandwidth_bytes_s": None,
                "latency_ms": None}
    logs = []
    with sync_playwright() as pw:
        browser = getattr(pw, engine).launch(headless=True)
        evidence["browser_version"] = browser.version
        context = browser.new_context(viewport={"width":640,"height":360}, device_scale_factor=1)
        context.add_init_script(INIT + (CPU if mode != "auto" else ""))
        context.route("**/*", lambda route: route.continue_() if
                      route.request.url.startswith((url+"/", "file:")) else route.abort())
        context.tracing.start(screenshots=True, snapshots=True, sources=True)
        page = context.new_page()
        page.on("pageerror", lambda err: evidence["errors"].append(str(err)))
        page.on("console", lambda msg: logs.append({"type":msg.type,"text":msg.text}))
        page.on("requestfailed", lambda req: logs.append({"request":req.url,"failure":req.failure}))
        try:
            t = time.monotonic()
            target = (ROOT/"prototype/standalone.html").as_uri() if mode == "offline" else url+"/index.html"
            page.goto(target, wait_until="load", timeout=60000)
            page.wait_for_function("""() => window.STRATA?.chunkCount >= 25 &&
                /FPS/.test(document.querySelector('#perf').textContent)""", timeout=90000)
            if mode != "offline":
                page.wait_for_function("() => document.querySelector('#perf').textContent.includes('RUST/WASM')", timeout=90000)
            else:
                page.wait_for_function("() => document.querySelector('#perf').textContent.includes('JS')", timeout=30000)
            evidence["cold_ready_ms"] = (time.monotonic()-t)*1000
            hud = page.locator("#perf").inner_text()
            evidence["initial_hud"] = hud
            evidence["renderer_tier"] = "webgl2" if "GPU" in hud else "cpu"
            if mode != "auto":
                assert "CPU" in hud, hud
            assert page.evaluate("STRATA.world") == evidence["world"]
            assert page.evaluate("STRATA.hash(-192,-72,7)") == 686371736
            assert abs(page.evaluate("STRATA.ground(123,96)") + 1.1312623064471732) < 1e-8
            page.locator("#start").click(timeout=30000)
            assert page.locator("#intro").is_hidden()
            # Release optional pointer lock before route; avoid asynchronous key clearing.
            page.evaluate("document.exitPointerLock?.()")
            page.wait_for_function("() => !document.pointerLockElement")
            page.keyboard.press("f")
            page.wait_for_function("() => document.querySelector('#zone').textContent.includes('ПОЛЁТ')", timeout=30000)
            start = page.evaluate("STRATA.position")
            initial_cell = [math.floor(start[k]/96) for k in ("x","z")]
            page.evaluate("qaFrames.length=0; qaRecord=true")
            page.keyboard.down("Shift")
            page.keyboard.down("w")
            try:
                page.wait_for_function("""start => Math.hypot(
                  STRATA.position.x-start.x,STRATA.position.z-start.z)>100""",
                  arg=start, timeout=120000)
            finally:
                page.keyboard.up("w")
                page.keyboard.up("Shift")
                page.evaluate("qaRecord=false")
            end = page.evaluate("STRATA.position")
            final_cell = [math.floor(end[k]/96) for k in ("x","z")]
            assert final_cell != initial_cell
            assert page.evaluate("STRATA.chunkCount") >= 25
            assert all(math.isfinite(v) for v in end.values())
            evidence.update(start=start, end=end, initial_cell=initial_cell, final_cell=final_cell,
                            final_chunks=page.evaluate("STRATA.chunkCount"))
            samples = page.evaluate("qaFrames")
            assert len(samples) >= 2 and all(math.isfinite(x) and x>0 for x in samples)
            samples.sort()
            evidence.update(frame_samples=len(samples), median_frame_ms=statistics.median(samples),
                            p95_frame_ms=samples[math.ceil(.95*len(samples))-1])
            evidence["transfer_bytes_observed"] = page.evaluate("""() =>
              [...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')]
              .reduce((n,e)=>n+(e.transferSize||0),0)""")
            if evidence["renderer_tier"] == "cpu":
                assert page.evaluate("""() => {
                  const c=document.querySelector('canvas'), a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
                  for(let i=4;i<a.length;i+=4) if(a[i]!==a[0]||a[i+1]!==a[1]||a[i+2]!==a[2]) return true;
                  return false;
                }"""), "blank CPU framebuffer"
            assert not evidence["errors"], evidence["errors"]
            evidence["status"] = "passed"
        finally:
            try:
                page.screenshot(path=str(out/"screen.png"),timeout=30000)
            finally:
                try:
                    context.tracing.stop(path=str(out/"trace.zip"))
                finally:
                    (out/"metrics.json").write_text(json.dumps(evidence,indent=2,ensure_ascii=False))
                    (out/"console.json").write_text(json.dumps(logs,indent=2,ensure_ascii=False))
                    context.close()
                    browser.close()
    print(json.dumps(evidence,ensure_ascii=False))

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--browser", choices=["chromium","firefox","webkit"], required=True)
    p.add_argument("--mode", choices=["auto","cpu","offline"],default="auto")
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(ROOT/"prototype")))
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        run(args.browser,args.mode,args.out,f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
        server.server_close()
