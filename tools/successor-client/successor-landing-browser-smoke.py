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
        page.goto(a.url+"?world=dev-successor&qa=1&approach=tower")
        page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error').textContent)",timeout=120000)
        assert snap()["ready"],page.locator("#error").inner_text()
        assert not snap()["discoveries"] and EXACT not in page.locator("#history").text_content()
        palette=page.evaluate("STRATA_S1_GPU_AUDIT()")
        save("actual-a02-readback.json",palette)
        assert SOURCE in palette["sourceCatalog"]["rawHashes"] and palette["sourceCatalog"]==palette["nearSourceCatalog"]
        assert not any(str(b["kind"]).startswith("successor-interior") for b in palette["batches"])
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
        assert len([u for u in requests if u.endswith("/landing-key-register.json")])==1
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
