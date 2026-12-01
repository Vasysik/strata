"""Verify the live deployed legacy commit, not a local copy. No deployment."""
import json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sha,out=sys.argv[1],Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
url="https://vasysik.github.io/strata/"
with sync_playwright() as pw:
 for name in ("chromium","firefox"):
    browser=getattr(pw,name).launch()
    ctx=browser.new_context(viewport={"width":640,"height":360})
    ctx.tracing.start(screenshots=True,snapshots=True,sources=True)
    page=ctx.new_page();errors=[];responses={}
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("response",lambda r:responses.update({r.url:r.status}))
    try:
        response=ctx.request.get(url+"build.json",timeout=30000)
        assert response.ok,(response.status,response.text()[:300])
        meta=response.json()
        (out/(name+"-build.json")).write_text(json.dumps(meta,indent=2))
        assert meta["commit"]==sha and meta["stage"]=="legacy-prototype",meta
        page.goto(url,timeout=60000)
        page.wait_for_function("() => window.STRATA?.chunkCount >= 25 && document.querySelector('#perf').textContent.includes('RUST/WASM')",timeout=90000)
        assert responses[url+"core/strata_core.wasm"]==200
        page.locator("#start").click()
        page.evaluate("document.exitPointerLock?.()")
        page.wait_for_function("() => !document.pointerLockElement")
        page.keyboard.press("f")
        page.wait_for_function("() => document.querySelector('#zone').textContent.includes('ПОЛЁТ')")
        start=page.evaluate("STRATA.position")
        page.keyboard.down("w")
        try:page.wait_for_function("s=>Math.hypot(STRATA.position.x-s.x,STRATA.position.z-s.z)>5",arg=start,timeout=30000)
        finally:page.keyboard.up("w")
        page.screenshot(path=str(out/(name+".png")))
        assert not errors,errors
    finally:
        (out/(name+".json")).write_text(json.dumps({"url":url,"responses":responses,"errors":errors,"browser":browser.version},indent=2))
        ctx.tracing.stop(path=str(out/(name+"-trace.zip")))
        ctx.close();browser.close()
