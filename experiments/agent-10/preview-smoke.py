"""Real browser smoke for staged legacy 3D preview. Run with an installed Playwright browser."""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

def run(root, out, engine):
    out.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    errors = []
    external = []
    base = f"http://127.0.0.1:{server.server_port}/"
    try:
        with sync_playwright() as pw:
            browser = getattr(pw, engine).launch()
            ctx = browser.new_context(viewport={"width": 960, "height": 640}, accept_downloads=True)
            ctx.tracing.start(screenshots=True, snapshots=True, sources=True)
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: external.append(r.url) if not r.url.startswith(base) and not r.url.startswith("blob:") else None)
            try:
                page.goto(base)
                page.wait_for_function("window.A10_ENGINE && document.querySelector('#menu').open")
                page.screenshot(path=str(out / "menu.png"))
                page.locator("#play").click()
                page.wait_for_timeout(300)
                start = page.evaluate("A10_ENGINE.pose")
                page.keyboard.down("w")
                page.wait_for_timeout(2200)
                page.keyboard.up("w")
                end = page.evaluate("A10_ENGINE.pose")
                distance = ((end["x"]-start["x"])**2+(end["z"]-start["z"])**2)**0.5
                assert distance > .5, (start, end)
                page.screenshot(path=str(out / "street.png"))
                page.keyboard.press("m")
                assert page.locator("#menu").evaluate("(d)=>d.open")
                assert page.locator("#atlas-grid .current").count() == 1
                assert "Посещено клеток" in page.locator("#atlas-info").inner_text()
                page.locator('[data-tab="journal"]').click()
                text = '<img src=x onerror=alert(1)>'
                page.locator("#note").fill(text)
                page.locator("#save-note").click()
                assert text in page.locator("#notes").inner_text()
                assert page.locator("#notes img").count() == 0
                page.screenshot(path=str(out / "journal.png"))
                with page.expect_download() as dl:
                    page.locator("#export").click()
                dl.value.save_as(str(out / "notebook.json"))
                assert json.loads((out / "notebook.json").read_text())["notes"][0]["text"] == text
                page.locator('[data-tab="settings"]').click()
                page.locator("#contrast").check()
                page.locator("#fov").fill("85")
                page.locator("#pixel").select_option("3")
                page.locator("#settings-form button[type=submit], #settings-form button:not([type])").click()
                assert page.locator("body.high").count() == 1
                page.locator('[data-tab="network"]').click()
                assert "Offline" in page.locator("#tab-network").inner_text()
                page.reload()
                page.locator('[data-tab="journal"]').click()
                assert text in page.locator("#notes").inner_text()
                assert page.locator("body.high").count() == 1
                page.locator('[data-tab="settings"]').click()
                assert page.locator("#fov").input_value() == "85"
                page.locator("#play").click()
                page.wait_for_timeout(200)
                page.evaluate("window.dispatchEvent(new Event('blur'))")
                assert page.locator("#menu").evaluate("(d)=>d.open")
                before = page.evaluate("A10_ENGINE.pose")
                page.keyboard.down("w")
                page.wait_for_timeout(500)
                page.keyboard.up("w")
                assert page.evaluate("A10_ENGINE.pose") == before
                page.evaluate("localStorage.setItem('strata:a10:legacy3d:v1','broken')")
                page.reload()
                assert "повреждены" in page.locator("#notice").inner_text()
                page.locator("#play").click()
                assert page.evaluate("localStorage.getItem('strata:a10:legacy3d:v1')") == "broken"
                assert not errors, errors
                assert not external, external
                (out / "result.json").write_text(json.dumps({"browser":engine,"start":start,"end":end,"distance_m":distance,"renderer":page.evaluate("A10_ENGINE.renderer"),"core":page.evaluate("A10_ENGINE.core"),"page_errors":errors,"external_requests":external,"focus_test":"synthetic blur event"},indent=2))
            finally:
                ctx.tracing.stop(path=str(out / "trace.zip"))
                ctx.close()
                browser.close()
    finally:
        server.shutdown()
        server.server_close()

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--browser",default="chromium",choices=["chromium","firefox","webkit"])
    a=p.parse_args()
    run(a.root.resolve(),a.out.resolve(),a.browser)
