"""Normal UI, no ?qa=1, no pose setters. Same site at a Pages-like subpath.
This is a release preflight, not the full P8 route or a live Pages deployment."""
import argparse
import hashlib
import json
import math
import re
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright


def need(v, msg):
    if not v:
        raise AssertionError(msg)


def inventory(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


def run(engine, site, out):
    out.mkdir(parents=True, exist_ok=True)
    before = inventory(site)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(site.parent)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/{site.name}/"
    report = {"browser": engine, "url": base, "normal_ui": True, "checks": {},
              "errors": [], "external": [], "http_errors": [], "measurements": {},
              "limitations": ["software GPU CI, not hardware acceptance", "subpath rehearsal, not live Pages",
                              "short UI input smoke, not complete route/signed save acceptance"]}
    try:
        with sync_playwright() as pw:
            opts = {"args": ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]} if engine == "chromium" else {"headless": False, "firefox_user_prefs": {"webgl.force-enabled": True}}
            browser = getattr(pw, engine).launch(**opts)
            report["version"] = browser.version
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, service_workers="block")
            def restrict(route):
                if route.request.url.startswith(base):
                    route.continue_()
                else:
                    report["external"].append(route.request.url)
                    route.abort()
            ctx.route("**/*", restrict)
            def socket(ws):
                report["external"].append(ws.url)
                ws.close()
            ctx.route_web_socket("**/*", socket)
            page = ctx.new_page()
            page.on("pageerror", lambda e: report["errors"].append(str(e)))
            page.on("response", lambda r: report["http_errors"].append([r.status,r.url]) if r.status >= 400 else None)
            def capture(name):
                return page.screenshot(path=str(out / (name + ".png")))
            def checkpoint(name, ok):
                report["checks"][name] = bool(ok)
                need(ok, name)
            def coords():
                page.locator('[data-tab="atlas"]').click()
                text = page.locator("#map-info").inner_text()
                m = re.search(r"X (-?\d+) / Z (-?\d+) см", text)
                need(m is not None, "normal map player coordinates absent: " + text)
                return tuple(map(int,m.groups()))
            def pause():
                page.keyboard.press("Escape")
                page.locator("#menu").wait_for(state="visible",timeout=5000)
                need(not page.locator("#error").inner_text(), "game runtime error: "+page.locator("#error").inner_text())
            def play():
                page.locator("#play").click()
                page.locator("#hud").wait_for(state="visible",timeout=10000)
                page.wait_for_timeout(500)
            try:
                started = time.monotonic()
                page.goto(base, wait_until="load")
                page.wait_for_function("!document.querySelector('#play').disabled || !!document.querySelector('#error').textContent",timeout=120000)
                report["measurements"]["cold_ready_ms_localhost"] = round((time.monotonic()-started)*1000)
                checkpoint("normal_boot", page.locator("#play").is_enabled() and not page.locator("#error").inner_text())
                checkpoint("no_debug_api", page.evaluate("!location.search && typeof STRATA_S1_QA==='undefined' && typeof STRATA_S1_TRACE==='undefined'"))
                capture("menu")
                page.locator('[data-tab="network"]').click()
                t = page.locator("#tab-network").inner_text()
                checkpoint("offline_disclosure", "Offline" in t and "E1" in t and "0" in t)
                page.locator('[data-tab="settings"]').click()
                page.locator("#dragLook").check()
                page.locator("#settings-form button", has_text="Применить").click()
                play()
                capture("street-start")
                pause()
                origin = coords()
                play()
                page.keyboard.down("w")
                try:
                    page.wait_for_timeout(2000)
                finally:
                    page.keyboard.up("w")
                page.wait_for_timeout(200)
                pause()
                moved = coords()
                report["measurements"]["keyboard_distance_cm"] = math.dist(origin,moved)
                checkpoint("keyboard_real_map_motion", math.dist(origin,moved) > 20)
                page.wait_for_timeout(300)
                checkpoint("pause_stable", coords() == moved)
                play()
                b = page.locator("#view").bounding_box()
                x,y = b["x"]+b["width"]/2,b["y"]+b["height"]/2
                shot = page.locator("#view").screenshot()
                page.mouse.move(x,y);page.mouse.down()
                try:
                    page.mouse.move(x+160,y+30,steps=12)
                    page.wait_for_timeout(600)
                finally:
                    page.mouse.up()
                shot2 = page.locator("#view").screenshot()
                checkpoint("drag_changes_view_pixels", shot != shot2)
                capture("street-after-drag")
                # Browser scheduling sample; not an engine FPS or reference hardware measurement.
                gaps = page.evaluate("""() => new Promise(resolve=>{let last=0,start=performance.now(),g=[];function f(t){if(last)g.push(t-last);last=t;if(t-start>=5000)resolve(g);else requestAnimationFrame(f)}requestAnimationFrame(f)})""")
                if gaps:
                    g=sorted(gaps)
                    report["measurements"]["raf_median_ms"] = g[len(g)//2]
                    report["measurements"]["raf_p95_ms"] = g[min(len(g)-1,math.ceil(.95*len(g))-1)]
                    report["measurements"]["raf_samples"] = len(g)
                pause()
                page.locator('[data-tab="notebook"]').click()
                capture("notebook")
                page.reload(wait_until="load")
                page.wait_for_function("!document.querySelector('#play').disabled || !!document.querySelector('#error').textContent",timeout=120000)
                checkpoint("reload_boot", page.locator("#play").is_enabled() and not page.locator("#error").inner_text())
                checkpoint("no_external_or_http_errors", not report["errors"] and not report["external"] and not report["http_errors"])
            except Exception as e:
                report["failure"] = str(e)
                try:
                    report["ui_error"] = page.locator("#error").inner_text(timeout=3000)
                    capture("failure")
                except Exception:
                    pass
            finally:
                ctx.close()
                browser.close()
    except Exception as e:
        report["failure"] = str(e)
    finally:
        server.shutdown();server.server_close()
        report["same_site_unchanged"] = before == inventory(site)
        report["passed"] = not report.get("failure") and report["same_site_unchanged"] and all(report["checks"].values()) and set(report["checks"]) == {"normal_boot", "no_debug_api", "offline_disclosure", "keyboard_real_map_motion", "pause_stable", "drag_changes_view_pixels", "reload_boot", "no_external_or_http_errors"}
        (out / "result.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
        print(json.dumps(report,ensure_ascii=False))
    return report["passed"]


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("site",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--browser",required=True,choices=["chromium","firefox"])
    a=p.parse_args()
    if not run(a.browser,a.site.resolve(),a.out.resolve()):
        raise SystemExit(1)
