"""Independent read-only observation of the actual A10 game. Not a route substitute."""
import argparse
import hashlib
import json
import math
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'qa'))
from game_gpu_004 import verify_gpu

OBSERVE = """() => ({
    state: (() => {try{return window.STRATA_S1_QA?.()??null}catch(e){return {observerError:String(e)}}})(),
    error:document.querySelector('#error')?.textContent??null,
    status:document.querySelector('#status')?.textContent??null,
    playDisabled:document.querySelector('#play')?.disabled??null,
    pointerLock:document.pointerLockElement?.id??null,
    focused:document.activeElement?.id??null,
    menuOpen:document.querySelector('#menu')?.open??null,
    inputEvents:window.__a11observedInput??[]
})"""
EVENTS = """(() => {
    const events=[];
    Object.defineProperty(window,'__a11observedInput',{get:()=>events.slice()});
    for(const type of ['pointerlockchange','pointerlockerror','pointerdown','pointermove',
       'pointerup','mousemove','keydown','keyup','blur','focus']){
       document.addEventListener(type,e=>{
         if(events.length<2048)events.push({type:e.type,trusted:e.isTrusted,
           target:e.target?.id??null,locked:document.pointerLockElement?.id??null,
           movementX:e.movementX??null,movementY:e.movementY??null,
           x:e.clientX??null,y:e.clientY??null,code:e.code??null});
       },{capture:true,passive:true});
    }
})()"""


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def files(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


def run(pw, engine, root, base, build, out):
    out.mkdir(parents=True, exist_ok=True)
    report = {"browser": engine, "checks": {}, "observations": {},
              "page_errors": [], "console": [], "requests_failed": [], "external_blocked": [],
              "http_errors": []}
    browser = None
    ctx = None
    page = None
    tracing = False
    def observe():
        return page.evaluate(OBSERVE)

    def state():
        return observe()["state"] or {}

    def record(name, callback):
        try:
            report["observations"][name] = callback()
            report["checks"][name] = "pass"
            return True
        except Exception as exc:
            report["checks"][name] = "fail"
            report["observations"][name] = {"exception": str(exc)}
            if page and not page.is_closed():
                try:
                    report["observations"][name]["at_failure"] = observe()
                    page.screenshot(path=str(out / (name + "-failure.png")), timeout=5000)
                except Exception:
                    pass
            return False

    def boot():
        start = time.monotonic()
        page.goto(base + "?qa=1", wait_until="load")
        page.wait_for_function("""() => {
            try {if(window.STRATA_S1_QA?.().ready)return true;}catch{}
            return !!document.querySelector('#error')?.textContent;
        }""", timeout=30000)
        obs = observe()
        need(obs["state"] and obs["state"].get("ready") is True,
             "game boot rejected: " + str(obs["error"]))
        need(obs["state"]["world"] == build["world_id"] and obs["state"]["planHash"] == build["plan_hash"]
             and obs["playDisabled"] is False, "identity/start gate")
        page.screenshot(path=str(out / "menu.png"))
        return {"elapsed_s": round(time.monotonic() - start, 3), "ui": obs}

    def gpu():
        result = page.evaluate("STRATA_S1_GPU_AUDIT()")
        (out / "gpu-audit.json").write_text(json.dumps(result, indent=2))
        expected = json.loads((out.parent / "gpu-native-expected.json").read_text())
        return verify_gpu(result, expected, build)

    def start_play():
        page.locator("#play").click()
        page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>0 && STRATA_S1_QA().feet", timeout=10000)
        obs = observe()
        need(obs["state"]["phase"] == 1 and obs["state"]["engine"]["triangles"] > 0, "normal game start")
        page.screenshot(path=str(out / "street.png"))
        return obs

    def mouse():
        before = observe()
        need(before["state"]["playing"], "game stopped before mouse")
        box = page.locator("#view").bounding_box()
        need(box is not None, "canvas unavailable")
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.move(x, y)
        if page.evaluate("document.pointerLockElement !== document.querySelector('#view')"):
            page.mouse.down()
            try:
                page.mouse.move(x+72, y+15, steps=8)
            finally:
                page.mouse.up()
        else:
            page.mouse.move(x+72, y+15, steps=8)
        prior = before["state"]["view"]["yaw"]
        page.wait_for_function("(v)=>Math.abs(STRATA_S1_QA().view.yaw-v)>0.01", arg=prior, timeout=5000)
        after = observe()
        return {"before": before, "after": after}

    def keyboard():
        before = state()
        need(before["playing"], "game stopped before keyboard")
        page.keyboard.down("w")
        try:
            page.wait_for_function("(t)=>STRATA_S1_QA().tick>=t || !STRATA_S1_QA().playing",
                                   arg=before["tick"] + 60, timeout=10000)
        finally:
            page.keyboard.up("w")
        after = state()
        distance = math.dist(before["feet"], after["feet"])
        need(after["playing"] and distance > 20 and after["tick"] >= before["tick"] + 60
             and after["engine"]["recoveries"] == after["engine"]["droppedEvents"] == "0",
             "keyboard movement/physics check: " + str({"distance_cm": distance, "after": after}))
        page.screenshot(path=str(out / "keyboard.png"))
        return {"start": before, "end": after, "distance_cm": distance}

    def pause():
        page.keyboard.press("Escape")
        page.wait_for_function("!STRATA_S1_QA().playing && document.querySelector('#menu').open", timeout=5000)
        first = state()
        page.wait_for_timeout(250)
        second = state()
        need(first["feet"] == second["feet"], "paused pose changed")
        return {"before": first, "after": second}

    def reload():
        page.reload(wait_until="load")
        page.wait_for_function("window.STRATA_S1_QA && STRATA_S1_QA().ready", timeout=30000)
        s = state()
        need(s["world"] == build["world_id"] and s["planHash"] == build["plan_hash"]
             and s["replicated"] == 0, "reload identity")
        return s

    try:
        browser = getattr(pw, engine).launch()
        report["version"] = browser.version
        ctx = browser.new_context(viewport={"width": 1280, "height": 720}, service_workers="block")
        ctx.add_init_script(EVENTS)
        def route(r):
            if r.request.url.startswith(base):
                r.continue_()
            else:
                report["external_blocked"].append(r.request.url)
                r.abort()
        ctx.route("**/*", route)
        def ws(socket):
            report["external_blocked"].append(socket.url)
            socket.close()
        ctx.route_web_socket("**/*", ws)
        ctx.tracing.start(screenshots=True, snapshots=True, sources=True)
        tracing = True
        page = ctx.new_page()
        page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
        page.on("console", lambda m: report["console"].append({"type": m.type, "text": m.text[:2000]}))
        page.on("requestfailed", lambda q: report["requests_failed"].append({"url": q.url, "failure": q.failure}))
        page.on("response", lambda r: report["http_errors"].append({"url": r.url, "status": r.status}) if r.status >= 400 else None)
        if record("boot", boot):
            record("gpu_readback", gpu)
            if record("normal_start", start_play):
                record("mouse_input", mouse)
                record("keyboard_input", keyboard)
                record("pause", pause)
                trace = page.evaluate("STRATA_S1_TRACE()")
                (out / "observed-trace.json").write_text(json.dumps(trace))
                record("reload_identity", reload)
        else:
            # Fresh probe canvas only after failed boot; never changes the game's renderer.
            report["observations"]["webgl2_probe_after_failure"] = page.evaluate("""() => {
                try {const gl=document.createElement('canvas').getContext('webgl2');
                    return {available:!!gl,version:gl?.getParameter(gl.VERSION)??null};}
                catch(e){return {available:false,error:String(e)}}
            }""")
        report["observations"]["final"] = observe()
        page.screenshot(path=str(out / "final.png"), timeout=5000)
    except Exception as exc:
        report["fatal"] = str(exc)
    finally:
        if ctx and tracing:
            ctx.tracing.stop(path=str(out / "trace.zip"))
        if ctx:
            ctx.close()
        if browser:
            browser.close()
        report["checks"]["offline_transport"] = "pass" if page and not report["external_blocked"] else "fail"
        report["checks"]["page_errors"] = "pass" if page and not report["page_errors"] else "fail"
        report["checks"]["http_errors"] = "pass" if page and not report["http_errors"] else "fail"
        report["full_route"] = "not run: independent boot/input regression only"
        report["persistence"] = "not accepted: reload identity is not notebook persistence"
        (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
        print(engine, json.dumps(report["checks"]), "boot detail:", report["observations"].get("boot", {}).get("exception", "none"))
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("site", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    root = args.site.resolve()
    out = args.out.resolve()
    build = json.loads((root / "build.json").read_text())
    before = files(root)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            results = [run(pw, b, root, f"http://127.0.0.1:{server.server_port}/", build, out / b)
                       for b in ("chromium", "firefox")]
        need(before == files(root), "immutable site modified")
        (out / "browser-summary.json").write_text(json.dumps({
            "same_site_unchanged": True, "browsers": {r["browser"]: r["checks"] for r in results},
            "full_game_accepted": False, "city_accepted": False}, indent=2) + "\n")
        expected = {"boot", "gpu_readback", "normal_start", "mouse_input", "keyboard_input", "pause",
                    "reload_identity", "offline_transport", "page_errors", "http_errors"}
        if not all(not r.get("fatal") and set(r["checks"]) == expected
                   and all(v == "pass" for v in r["checks"].values()) for r in results):
            raise SystemExit(1)
    finally:
        server.shutdown()
        server.server_close()
