"""Exercise real C1 browser module under a repository prefix, including corrupt fixture."""
import json
import shutil
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

def main():
    source,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
    assert (source/"strata_web.wasm").is_file()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        dest=root/"strata"/"experiments"/"a01"
        shutil.copytree(source,dest)
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{server.server_port}/strata/experiments/a01/"
        try:
            with sync_playwright() as pw:
                for engine in ("chromium","firefox"):
                    browser=getattr(pw,engine).launch()
                    ctx=browser.new_context()
                    ctx.tracing.start(screenshots=True,snapshots=True,sources=True)
                    page=ctx.new_page()
                    errors=[]
                    page.on("pageerror",lambda e: errors.append(str(e)))
                    try:
                        page.goto(url)
                        page.locator('#status[data-result="pass"]').wait_for(timeout=30000)
                        assert page.locator("#vectors").inner_text().strip()==(source/"vectors.txt").read_text().strip()
                        page.screenshot(path=str(out/("c1-"+engine+".png")),full_page=True)
                        page.route("**/vectors.txt",lambda route:route.fulfill(status=200,content_type="text/plain",body="invalid golden"))
                        page.reload()
                        page.locator('#status[data-result="fail"]').wait_for(timeout=30000)
                        assert "golden mismatch" in page.locator("#status").inner_text()
                        assert not errors,errors
                    finally:
                        (out/("c1-"+engine+".json")).write_text(json.dumps({"errors":errors,"browser":browser.version},indent=2))
                        ctx.tracing.stop(path=str(out/("c1-"+engine+"-trace.zip")))
                        ctx.close();browser.close()
        finally:
            server.shutdown();server.server_close()
if __name__=="__main__": main()
