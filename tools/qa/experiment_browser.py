"""QA-owned browser checks of actual generated outputs and A10 app."""
import argparse
import json
import threading
import xml.etree.ElementTree as ET
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

def preview(page, path):
    assert path.is_file() and path.stat().st_size > 100, path
    page.goto(path.as_uri())
    assert page.locator("body").inner_text().strip() or page.locator("canvas,svg,img").count()
    page.wait_for_timeout(500)

def a10(page, url, out):
    page.goto(url)
    page.locator("#enter").click()
    for _ in range(10): page.keyboard.press("d")
    for _ in range(6): page.locator('[data-dir="2"]').click()
    assert page.locator("#history li").count() == 3
    note = '<img src=x onerror=alert(1)>'
    page.locator("#note").fill(note)
    page.locator("#share").check()
    page.locator("#save-note").click()
    assert note in page.locator("#notes").inner_text()
    assert page.locator("#notes img").count() == 0
    assert "pending: 1" in page.locator("#status").inner_text()
    page.locator("#pause").click()
    page.locator("#contrast").check()
    page.locator("#resume").click()
    assert page.locator("body.high").count() == 1
    page.reload()
    page.locator("#enter").click()
    assert note in page.locator("#notes").inner_text()
    assert "replicated: 0" in page.locator("#status").inner_text()
    with page.expect_download() as dl:
        page.locator("#export").click()
    dl.value.save_as(str(out/"export.json"))
    assert json.loads((out/"export.json").read_text())["notes"]
    page.screenshot(path=str(out/"exploration.png"),full_page=True)
    page.evaluate("localStorage.setItem('strata:a10:fixture:v1','broken')")
    page.reload()
    assert "повреждено" in page.locator("#notice").inner_text()
    page.locator("#enter").click()
    assert page.evaluate("localStorage.getItem('strata:a10:fixture:v1')") == "broken"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["preview","geometry","a10"])
    p.add_argument("source",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("engine",nargs="?",default="chromium")
    a=p.parse_args()
    source=a.source.resolve()
    out=a.out.resolve()/("browser-"+a.engine)
    out.mkdir(parents=True,exist_ok=True)
    server=None
    errors=[]
    with sync_playwright() as pw:
        browser=getattr(pw,a.engine).launch()
        ctx=browser.new_context(viewport={"width":1200,"height":900},accept_downloads=True)
        ctx.tracing.start(screenshots=True,snapshots=True,sources=True)
        page=ctx.new_page()
        page.on("pageerror",lambda e: errors.append(str(e)))
        try:
            if a.mode=="preview":
                preview(page,source)
            elif a.mode=="geometry":
                objs=list(source.rglob("*.obj"))
                svgs=list(source.rglob("*.svg"))
                csvs=list(source.rglob("*.csv"))
                assert objs and svgs and csvs
                for obj in objs:
                    t=obj.read_text()
                    assert "\nv " in "\n"+t and "\nf " in "\n"+t
                for svg in sorted(svgs):
                    root = ET.parse(svg).getroot()
                    assert root.tag.endswith("}svg") or root.tag == "svg"
                    page.set_content("<html><body>"+svg.read_text()+"</body></html>")
                    assert page.locator("svg").count()==1
                page.set_content("<html><body>"+sorted(svgs)[0].read_text()+"</body></html>")
                assert page.locator("svg").count()==1
            else:
                server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(source)))
                threading.Thread(target=server.serve_forever,daemon=True).start()
                a10(page,f"http://127.0.0.1:{server.server_port}/",out)
            assert not errors,errors
        finally:
            try: page.screenshot(path=str(out/"screen.png"),full_page=a.mode!="geometry", timeout=60000)
            finally:
                ctx.tracing.stop(path=str(out/"trace.zip"))
                (out/"errors.json").write_text(json.dumps(errors))
                ctx.close()
                browser.close()
                if server:
                    server.shutdown()
                    server.server_close()
if __name__=="__main__": main()
