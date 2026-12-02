"""Real AGC2 STRATA entry, generated buildings, GPU readback, and ordinary keyboard crossing."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

def run(a):
    u=urlsplit(a.url)
    assert u.scheme=="http" and u.hostname in ("127.0.0.1","localhost") and not u.query
    origin=f"{u.scheme}://{u.netloc}/"
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        opts=({"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]}
              if a.browser=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}})
        browser=getattr(pw,a.browser).launch(**opts)
        page=browser.new_page(viewport={"width":1280,"height":800})
        errors,requests,bad=[],[],[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("request",lambda r:requests.append(r.url))
        page.on("response",lambda r:bad.append([r.status,r.url]) if r.status>=400 else None)
        def save(n,v):(out/n).write_text(json.dumps(v,indent=2))
        snap=lambda:page.evaluate("STRATA_S1_QA()")
        def drag(a,b,y=365):
            page.mouse.move(a,y);page.mouse.down()
            try:page.mouse.move(b,y,steps=8)
            finally:page.mouse.up()
        def receipt(name,n,triangles):
            a=page.evaluate("STRATA_S1_GPU_AUDIT()");save(name,a)
            assert a["domain"]=="DEV-PRISM-CLUSTER-v2" and a["backend"]=="WebGL2"
            tiles=[b for b in a["batches"] if b["kind"]==10]
            places=[b for b in a["batches"] if b["kind"]=="successor-exterior"]
            assert len(tiles)==4 and len(places)==n and sum(b["count"] for b in places)==triangles*3
            assert len(a["materialPages"])==n and len(a["sourceCatalog"]["rawHashes"])==n
            assert a["sourceCatalog"]==a["nearSourceCatalog"] and not a["sourceCatalog"]["planHashes"]
        before=None
        try:
            page.goto(a.url+"?world=dev-successor&qa=1"+("&weather=baseline" if a.baseline else ""))
            page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error').textContent)",timeout=120000)
            assert snap()["ready"],page.locator("#error").inner_text()
            assert snap()["feet"] is None and not snap()["playing"]
            receipt("west-readback.json",23,8540)
            assert page.evaluate("STRATA_S1_STREAM().source.loads") ==23
            page.locator("[data-tab=settings]").click();page.locator("#dragLook").check()
            page.locator("#settings-form button[type=submit], #settings-form button:not([type])").last.click()
            page.locator("#play").click()
            page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine?.frames>1",timeout=20000)
            drag(500,780)
            page.wait_for_function("""() => {
              const e=STRATA_S1_QA().engine;
              return e && e.yawCd>=4000 && e.yawCd<=5000 && e.visibleRawParcels.length>=2;
            }""",timeout=12000)
            before=snap()
            page.screenshot(path=str(out/"west-generated-streets.png"))
            # The already native-verified overlap line is heading (+0.97,+0.24).
            drag(440,808)
            page.wait_for_function("STRATA_S1_QA().engine.yawCd>=10100 && STRATA_S1_QA().engine.yawCd<=10600",timeout=12000)
            avenue=snap();save("avenue-camera.json",avenue)
            page.screenshot(path=str(out/"west-avenue.png"))
            page.keyboard.down("w")
            try:
                page.wait_for_function("""() => {
                  const q=STRATA_S1_QA();
                  return q.playing && q.engine?.windowWest===-10 && q.feet?.[0]>=-98900;
                }""",timeout=60000)
            finally:
                page.keyboard.up("w")
            after=snap();record=page.evaluate("STRATA_S1_STREAM()");save("window-transfer.json",record)
            assert record["windowWest"]==-10 and record["source"]["loads"]==36
            transfer=record["transfers"][-1]
            assert transfer["from"]==-11 and transfer["to"]==-10 and transfer["exactPose"]
            assert transfer["poseBefore"]==transfer["poseAfter"]
            assert after["tick"]>before["tick"] and after["engine"]["frames"]>before["engine"]["frames"]
            assert after["engine"]["recoveries"]=="0" and after["engine"]["grounded"]
            receipt("middle-readback.json",22,8350)
            assert len([r for r in requests if "/successor-input/agc2/" in r])==36,requests
            assert all(r.startswith(origin) or r.startswith("blob:") for r in requests),requests
            legacy={"/scene.json","/history.json","/city-catalog.json","/release-atlas.json","/strata-score.wav"}
            assert not any(urlsplit(r).path in legacy or "/city-buildings/" in r for r in requests),requests
            assert not errors and not bad,(errors,bad)
            page.screenshot(path=str(out/"middle-generated-streets.png"))
            save("result.json",{"browser":a.browser,"before":before,"after":after,"pass":True,"windowTransfer":transfer,
                                "sourceLoads":record["source"]["loads"],"oldSceneFetched":False})
            print("PASS actual AGC2 WebGL2 visibility and normal control west-to-middle crossing",a.browser)
        finally:
            save("requests.json",requests);save("errors.json",{"pageErrors":errors,"badResponses":bad})
            if before is None:
                page.screenshot(path=str(out/"boot.png"))
            browser.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("url");p.add_argument("out",type=Path)
    p.add_argument("--baseline",action="store_true");p.add_argument("--browser",choices=["chromium","firefox"],default="chromium");run(p.parse_args())
