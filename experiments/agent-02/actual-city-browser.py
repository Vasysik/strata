import json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
base,out,name=sys.argv[1],Path(sys.argv[2]),sys.argv[3]
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 kw={"args":["--enable-unsafe-swiftshader"]} if name=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}}
 browser=getattr(pw,name).launch(**kw);page=browser.new_page(viewport={"width":1280,"height":920})
 errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
 page.goto(base+"?qa=1");page.wait_for_function("() => globalThis.STRATA_S1_QA?.().ready",timeout=90000)
 count=page.evaluate("async()=>{const t=await import('./render/actual-city-test.mjs');globalThis.cityQA=await t.begin();return cityQA.windows.length;}")
 reports=[]
 try:
  for i in range(count):
   report=page.evaluate("i=>cityQA.step(i)",i);reports.append(report)
   if i in (0,1,count//2,count-1):page.locator("#a02-city-qa").screenshot(path=str(out/f"window-{i}.png"))
  result=page.evaluate("()=>cityQA.finish()")
  (out/"report.json").write_text(json.dumps(dict(browser=browser.version,errors=errors,**result),indent=2))
  assert not errors,errors
 except Exception:
  (out/"partial.json").write_text(json.dumps(dict(browser=browser.version,errors=errors,reports=reports),indent=2));page.screenshot(path=str(out/"failed.png"));raise
 browser.close()
