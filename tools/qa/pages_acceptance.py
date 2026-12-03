"""Check actual downloaded Pages artifact at repository URL prefix; never deploy."""
import hashlib
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image

def main():
    root, sha, out = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]).resolve()
    site=root/"strata"
    out.mkdir(parents=True,exist_ok=True)
    metadata=json.loads((site/"build.json").read_text())
    # PR workflows may build a synthetic merge commit. The pinned run is verified
    # independently by the connector; record both exact identities.
    assert metadata.get("stage")=="legacy-prototype"
    assert len(metadata.get("commit",""))==40
    if "--exact-commit" in sys.argv[4:]:
        assert metadata["commit"]==sha,metadata
    paths=["index.html","game.js","standalone.html","core/strata_core.wasm","build.json"]
    assert all((site/p).is_file() and (site/p).stat().st_size>0 for p in paths)
    (out/"package.json").write_text(json.dumps({"pr_head":sha,"build":metadata,"files":{p:hashlib.sha256((site/p).read_bytes()).hexdigest() for p in paths}},indent=2))
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}/strata/"
    try:
        with sync_playwright() as pw:
            for name in ("chromium","firefox"):
                browser=getattr(pw,name).launch()
                ctx=browser.new_context(viewport={"width":640,"height":360})
                ctx.tracing.start(screenshots=True,snapshots=True,sources=True)
                page=ctx.new_page()
                errors=[]; responses={}
                page.on("pageerror",lambda e: errors.append(str(e)))
                page.on("response",lambda r: responses.update({r.url:{"status":r.status,"type":r.headers.get("content-type","")}}))
                try:
                    page.goto(url)
                    page.wait_for_function("() => window.STRATA?.chunkCount >= 25 && document.querySelector('#perf').textContent.includes('RUST/WASM')",timeout=90000)
                    assert responses[url+"game.js"]["status"]==200
                    wasm=responses[url+"core/strata_core.wasm"]
                    assert wasm["status"]==200 and "application/wasm" in wasm["type"]
                    page.locator("#start").click()
                    assert page.locator("#intro").is_hidden()
                    page.evaluate("document.exitPointerLock?.()")
                    page.wait_for_function("() => !document.pointerLockElement")
                    page.keyboard.press("f")
                    page.wait_for_function("() => document.querySelector('#zone').textContent.includes('ПОЛЁТ')")
                    start=page.evaluate("STRATA.position")
                    page.keyboard.down("w")
                    try: page.wait_for_function("s=>Math.hypot(STRATA.position.x-s.x,STRATA.position.z-s.z)>5",arg=start,timeout=30000)
                    finally: page.keyboard.up("w")
                    page.screenshot(path=str(out/(name+".png")))
                    im=Image.open(out/(name+".png")).convert("RGB")
                    assert len(im.getcolors(1000000) or [])>=8
                    assert not errors,errors
                    page.goto(url+"standalone.html")
                    page.wait_for_function("() => window.STRATA?.chunkCount >= 25",timeout=90000)
                    assert not errors,errors
                finally:
                    (out/(name+".json")).write_text(json.dumps({"responses":responses,"errors":errors,"browser":browser.version},indent=2))
                    ctx.tracing.stop(path=str(out/(name+"-trace.zip")))
                    ctx.close();browser.close()
    finally:
        server.shutdown();server.server_close()
if __name__=="__main__": main()
