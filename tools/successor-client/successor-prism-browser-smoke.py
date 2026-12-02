"""Real browser smoke for the shared local STRATA prism game, no pose or clock injection."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

def run(a):
    url = urlsplit(a.url)
    if url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost") or url.query:
        raise ValueError("The actual pilot only runs on local loopback")
    origin = f"{url.scheme}://{url.netloc}"
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        opts = ({"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]}
                if a.browser == "chromium" else
                {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}})
        if a.executable:
            opts["executable_path"] = a.executable
        browser = getattr(pw,a.browser).launch(**opts)
        page = browser.new_page(viewport={"width":1280,"height":800})
        errors, requests, bad = [], [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.on("response", lambda r: bad.append((r.status,r.url)) if r.status >= 400 else None)
        before = None
        try:
            page.goto(a.url+"?world=dev-successor&qa=1")
            page.wait_for_function(
                "window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error').textContent)",
                timeout=120000)
            snap = lambda: page.evaluate("STRATA_S1_QA()")
            assert snap()["ready"], page.locator("#error").inner_text()
            assert snap()["feet"] is None and not snap()["playing"], "Play must be a real gesture"
            audit = page.evaluate("STRATA_S1_GPU_AUDIT()")
            (out/"gpu-readback.json").write_text(json.dumps(audit,indent=2))
            assert audit["domain"] == "DEV-PRISM-v1" and audit["backend"] == "WebGL2"
            tiles = [b for b in audit["batches"] if b["kind"] == 10]
            buildings = [b for b in audit["batches"] if b["kind"] == "successor-exterior"]
            assert len(tiles) == 8 and all(b["count"]==600 for b in tiles)
            assert len(buildings) == 2 and sum(b["count"] for b in buildings) == 1542
            assert len(audit["materialPages"]) == 2
            assert audit["sourceCatalog"] == audit["nearSourceCatalog"]
            assert not audit["sourceCatalog"]["planHashes"] and len(audit["sourceCatalog"]["rawHashes"]) == 2
            page.locator("[data-tab=settings]").click()
            page.locator("#dragLook").check()
            page.locator("#settings-form button[type=submit], #settings-form button:not([type])").last.click()
            page.locator("#play").click()
            page.wait_for_function("""() => {
              const q = STRATA_S1_QA();
              return q.playing && q.phase===1 && Array.isArray(q.feet) && q.engine?.frames>1;
            }""", timeout=20000)
            # The real near house is approximately 45 degrees NE of spawn.
            # Normal drag-look, not a QA orientation or pose injection.
            page.mouse.move(600,380)
            page.mouse.down()
            try:
                page.mouse.move(880,380,steps=6)
            finally:
                page.mouse.up()
            page.wait_for_function("""() => {
              const e=STRATA_S1_QA().engine;
              return e && e.yawCd>=4000 && e.yawCd<=5000 &&
                e.visibleRawParcels.includes('c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9');
            }""",timeout=12000)
            before = snap()
            page.screenshot(path=str(out/"first-frame.png"))
            page.keyboard.down("w")
            try:
                page.wait_for_function("""p => {
                  const q=STRATA_S1_QA();
                  return q.playing && q.feet && q.feet[0]-p[0]>=100 && p[2]-q.feet[2]>=100;
                }""",arg=before["feet"],timeout=15000)
            finally:
                page.keyboard.up("w")
            after = snap()
            assert after["tick"] > before["tick"] and after["engine"]["frames"] > before["engine"]["frames"]
            assert after["engine"]["recoveries"] == "0" and after["engine"]["droppedEvents"] == "0"
            assert after["engine"]["gpuAuditRevision"] == 1 and after["engine"]["grounded"]
            assert not errors and not bad,(errors,bad)
            assert all(r.startswith(origin+"/") or r.startswith("blob:") for r in requests), requests
            legacy_files = {"/scene.json","/history.json","/city-catalog.json","/context.bin","/dev-manifest.bin","/release-atlas.json","/strata-score.wav"}
            assert not any(urlsplit(r).path in legacy_files or "/city-buildings/" in r or "/materials/lots/" in r for r in requests), requests
            assert len([r for r in requests if "/successor-input/raw-exteriors/" in r]) == 2,requests
            page.screenshot(path=str(out/"moved-frame.png"))
            (out/"result.json").write_text(json.dumps({"browser":a.browser,"rawExteriorTriangles":514,
                "originalC1Tiles":8,"webgl2Readback":True,"legacyFetches":0,"before":before,"after":after},indent=2))
            print("PASS actual WebGL2 readback, Play and keyboard locomotion", a.browser)
        finally:
            (out/"requests.json").write_text(json.dumps(requests,indent=2))
            (out/"errors.json").write_text(json.dumps({"pageErrors":errors,"badResponses":bad},indent=2))
            if before is None:
                page.screenshot(path=str(out/"boot.png"))
            browser.close()

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    p.add_argument("out",type=Path)
    p.add_argument("--browser",choices=["chromium","firefox"],default="chromium")
    p.add_argument("--executable")
    run(p.parse_args())
