import json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
base,out,name=sys.argv[1],Path(sys.argv[2]),sys.argv[3]
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 kw={"args":["--enable-unsafe-swiftshader"]} if name=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}}
 browser=getattr(pw,name).launch(**kw);page=browser.new_page(viewport={"width":1280,"height":920})
 errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
 page.goto(base+"?qa=1")
 page.wait_for_function("() => globalThis.STRATA_S1_QA?.().ready",timeout=90000)
 report={}
 for scene in ["scene.json","qa-c1-natural.json","qa-natural.json","qa-codec-fixture.json"]:
  try:
   result=page.evaluate("async n=>{const t=await import('./render/dev-runtime-test.mjs');globalThis.a02qa=await t.testScene(n);return a02qa.result;}",scene)
   report[scene]=result
   page.locator("#a02-qa-canvas").screenshot(path=str(out/(scene+".png")))
   page.evaluate("()=>{a02qa.engine.dispose();document.querySelector('#a02-qa-canvas').remove();}")
  except Exception:
   (out/"partial.json").write_text(json.dumps(dict(report=report,errors=errors),indent=2))
   page.screenshot(path=str(out/"failed.png"))
   raise
 (out/"report.json").write_text(json.dumps(dict(browser=browser.version,scope="actual 004 regression and natural C1 source under DEV context; A01 two-plan fixture only",scenes=report,errors=errors),indent=2))
 assert not errors,errors
 browser.close()
