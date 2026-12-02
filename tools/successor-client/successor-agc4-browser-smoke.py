"""Shared game only: begin outside, physically walk to supported landing, then discover one exact trace."""
import argparse
import json
import math
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

SOURCE='2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14'
TRACE='5813928e88aba395c03e8f7930bae1608ccd9b52d792dca50351fbaa520bcd0f'
LABEL='Журнал заселения'
EXACT='Жильцы получали ключи и расписывались в журнале заселения.'
AUTH='Свидетельство из моделируемой истории дома.'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("url");p.add_argument("out",type=Path)
p.add_argument("--variant",choices=("open","closed"),required=True)
p.add_argument("--browser",choices=["chromium","firefox"],required=True)
a=p.parse_args()
url=urlsplit(a.url)
assert url.scheme=='http' and url.hostname in ('127.0.0.1','localhost') and not url.query
a.out.mkdir(parents=True,exist_ok=True)
def save(n,v):(a.out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2))
with sync_playwright() as pw:
    opts=({"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]}
          if a.browser=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}})
    browser=getattr(pw,a.browser).launch(**opts)
    page=browser.new_page(viewport={"width":1280,"height":800})
    requests,errors,bad=[],[],[]
    page.on("request",lambda x:requests.append(x.url))
    page.on("pageerror",lambda x:errors.append(str(x)))
    page.on("response",lambda x:bad.append([x.status,x.url]) if x.status>=400 else None)
    snap=lambda:page.evaluate("STRATA_S1_QA()")
    try:
        page.goto(a.url+"?world=dev-successor&qa=1&approach=tower&fixedDoors="+a.variant)
        page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error').textContent)",timeout=120000)
        assert snap()["ready"],page.locator("#error").inner_text()
        assert not snap()["discoveries"] and EXACT not in page.locator("#history").text_content()
        palette=page.evaluate("STRATA_S1_GPU_AUDIT()")
        save("actual-a02-readback.json",palette)
        assert SOURCE in palette["sourceCatalog"]["rawHashes"] and palette["sourceCatalog"]==palette["nearSourceCatalog"]
        rows=[b for b in palette["batches"] if str(b["kind"]).startswith("successor-interior")]
        assert len(rows)==71 and sum(b["count"] for b in rows)==392*36
        assert next(x for x in rows if x["doorId"]=="55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce")["doorState"]==a.variant
        page.locator("[data-tab=settings]").click();page.locator("#dragLook").check()
        page.locator("#settings-form button[type=submit], #settings-form button:not([type])").last.click()
        page.locator("#play").click()
        page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine?.frames>1",timeout=20000)
        outside=snap()
        assert not page.locator("#discover").is_visible()
        page.keyboard.press("f")
        assert snap()["playing"] and not snap()["discoveries"] and EXACT not in page.locator("#history").text_content()
        page.screenshot(path=str(a.out/"outside.png"))

        page.keyboard.down("w")
        try:page.wait_for_function("""() => STRATA_S1_QA().feet?.[2] > 46000 &&
                                document.querySelector('#discover').hidden===false""",timeout=25000)
        finally:page.keyboard.up("w")
        inside=snap()
        x,y,z=inside["feet"]
        assert math.hypot(x+96250,z-46247.5)<=26 and abs(y-76637)<=8 and inside["engine"]["grounded"]
        assert inside["engine"]["recoveries"]=="0" and not inside["discoveries"] and EXACT not in page.locator("#history").text_content()
        page.screenshot(path=str(a.out/"supported-landing-prompt.png"))
        page.keyboard.press("f")
        page.locator("#history").get_by_text(EXACT,exact=True).wait_for()
        assert LABEL in page.locator("#history").text_content() and AUTH in page.locator("#history").text_content()
        after=snap()
        assert not after["playing"] and after["discoveries"]==[TRACE]
        trail=page.evaluate("STRATA_S1_TRACE(5000)")["samples"]
        assert len(trail)>8 and all(abs(t["feet"][1]-u["feet"][1])<=22*(u["tick"]-t["tick"]) for t,u in zip(trail,trail[1:]))
        assert not errors and not bad and all(u.startswith(a.url) or u.startswith("blob:") for u in requests)
        assert len([u for u in requests if u.endswith("/authored-interiors.json")])==1
        page.locator("#play").click()
        page.wait_for_function("STRATA_S1_QA().playing")
        def go(axis,target,tol=9):
            for attempt in range(12):
                current=snap()["feet"][axis]
                if abs(current-target)<=tol:return
                pos=target>current
                key=(("a" if pos else "d") if axis==0 else ("w" if pos else "s"))
                if abs(current-target)<45:
                    page.keyboard.press(key,delay=18)
                    page.wait_for_timeout(35)
                    continue
                sign=">=" if pos else "<="
                page.keyboard.down(key)
                try:page.wait_for_function(f"STRATA_S1_QA().feet?.[{axis}] {sign} {target+(-4 if pos else 4)}",timeout=12000)
                finally:page.keyboard.up(key)
                page.wait_for_timeout(40)
            raise AssertionError((axis,target,snap()["feet"]))
        go(2,46228)
        if a.variant=="open":
            go(0,-96545);go(2,46986);go(0,-97000)
            page.locator("#discover").wait_for(state="visible")
            page.screenshot(path=str(a.out/"actual-kitchen.png"))
            page.keyboard.press("f")
            page.locator("#history").get_by_text("Домовая памятка",exact=True).wait_for()
        else:
            page.keyboard.down("d")
            try:
                page.wait_for_function("STRATA_S1_QA().feet?.[0]<-96445",timeout=15000)
                page.wait_for_timeout(500);r0=snap()
                page.wait_for_timeout(550);r1=snap()
            finally:page.keyboard.up("d")
            assert abs(r0["feet"][0]-r1["feet"][0])<=1 and r1["tick"]-r0["tick"]>=25
            assert 24<=r1["feet"][0]+96491.2<=37
            assert not page.locator("#discover").is_visible()
        assert snap()["engine"]["recoveries"]=="0"
        save("fixed-state-result.json",snap())
        save("route.json",{"before":outside,"supportedLanding":inside,"after":after,"trace":TRACE,
            "actualWorldWrites":0,"earlyDiscoveryRejected":True,"rendererAndPhysicsSourceHash":SOURCE})
        save("physical-trail.json",trail)
        page.screenshot(path=str(a.out/"source-labeled-ledger.png"))
        print("PASS original AGC3 same-game key-register trace only at exact supported landing",a.browser)
    finally:
        save("requests.json",requests);save("errors.json",{"pageErrors":errors,"badResponses":bad})
        if not (a.out/"route.json").exists():
            page.screenshot(path=str(a.out/"failure.png"))
            try:save("failure-state.json",snap())
            except Exception:pass
        browser.close()
