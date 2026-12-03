import json,sys,math,hashlib,time
from pathlib import Path
from playwright.sync_api import sync_playwright
base,out,engine=sys.argv[1],Path(sys.argv[2]),sys.argv[3]
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 # Use the same software WebGL2-capable Firefox runner as reviewed A05 #34.
 kwargs={"args":["--enable-unsafe-swiftshader"]} if engine=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}}
 browser=getattr(pw,engine).launch(**kwargs)
 page=browser.new_page(viewport={"width":1280,"height":720})
 errors=[];console=[];page.on("pageerror",lambda e: errors.append(str(e)));page.on("console",lambda m:console.append([m.type,m.text]))
 page.goto(base+"?qa=1")
 try:
  page.wait_for_function("() => globalThis.STRATA_S1_QA?.().ready && globalThis.STRATA_STREAM_QA",timeout=90000)
 except Exception:
  diag=page.evaluate("() => ({error:document.getElementById('error')?.textContent,status:document.getElementById('status')?.textContent,webgl2:!!document.createElement('canvas').getContext('webgl2'),qa:globalThis.STRATA_S1_QA?.()})")
  (out/"boot-failure.json").write_text(json.dumps(dict(browser=browser.version,diagnostic=diag,errors=errors,console=console),indent=2))
  page.screenshot(path=str(out/"boot-failure.png"))
  raise
 def snapshot():return page.evaluate("() => STRATA_S1_QA()")
 def stream():return page.evaluate("() => STRATA_STREAM_QA.stats()")
 def audit():return page.evaluate("() => STRATA_STREAM_QA.fullAudit()")
 def collision():return page.evaluate("() => STRATA_STREAM_QA.collisionAudit()")
 page.locator("#play").click()
 page.wait_for_function("() => STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>2")
 # A10 returns feet=null until the first authoritative A07 pose. Use real
 # keyboard input and await that pose, never construct a synthetic snapshot.
 page.keyboard.down("w")
 try:page.wait_for_function("() => {const s=STRATA_S1_QA();return s.playing&&Array.isArray(s.feet)&&s.view&&s.tick>0;}",timeout=15000)
 finally:page.keyboard.up("w")
 start=snapshot();first=stream();full=audit();near=collision();started_at=time.monotonic()
 assert first["activeTiles"]>=40 and first["activeTiles"]<=53 and first["missing"]==0 and first["committed"]>=1,first
 assert len(full["sourceCatalog"]["tileHashes"])==first["activeTiles"] and len(near["sourceCatalog"]["tileHashes"])==4
 assert len(near["batches"])==6 and near["meshBytes"]==1354080
 page.screenshot(path=str(out/"start.png"))
 # Actual keyboard movement along A04 street. No pose injection, no fake camera.
 start_chunk=math.floor(start["feet"][0]/10000)
 deadline=time.monotonic()+120
 while time.monotonic()<deadline:
  s=snapshot()
  if math.floor(s["feet"][0]/10000)>start_chunk:break
  assert s["playing"] and s["engine"]["recoveries"]=="0" and s["engine"]["droppedEvents"]=="0",s
  # Heading uses only actual observed yaw. Select real key(s) to move +X.
  yaw=s["view"]["yaw"];dirs=[("w",0),("w+d",math.pi/4),("d",math.pi/2),("s+d",3*math.pi/4),("s",math.pi),("s+a",-3*math.pi/4),("a",-math.pi/2),("w+a",-math.pi/4)]
  keys=min(dirs,key=lambda d:abs(math.atan2(math.sin(math.pi/2-yaw-d[1]),math.cos(math.pi/2-yaw-d[1]))))[0].split("+")
  for k in keys:page.keyboard.down(k)
  try:page.wait_for_timeout(300)
  finally:
   for k in reversed(keys):page.keyboard.up(k)
 else:raise AssertionError(("actual player failed to cross terrain chunk",snapshot(),stream()))
 page.wait_for_function("() => STRATA_STREAM_QA.stats().committed>=2 && !STRATA_STREAM_QA.stats().loading",timeout=30000)
 end=snapshot();elapsed=time.monotonic()-started_at;last=stream();after=audit();near_after=collision()
 assert last["error"] is None and last["failed"]==0 and last["cacheEntries"]<=96 and last["activeRecords"]<=64
 assert last["center"]!=first["center"] and last["cacheHits"]>0
 assert set(full["sourceCatalog"]["tileHashes"])!=set(after["sourceCatalog"]["tileHashes"])
 assert near["batches"]==near_after["batches"] and near["sourceCatalog"]==near_after["sourceCatalog"]
 assert after["meshBytes"]<=8000000 and end["engine"]["recoveries"]=="0" and end["engine"]["droppedEvents"]=="0"
 page.screenshot(path=str(out/"crossed-chunk.png"))
 if snapshot()["playing"]:page.keyboard.press("Escape")
 page.wait_for_function("() => !STRATA_S1_QA().playing")
 transaction=page.evaluate("() => STRATA_STREAM_QA.transactionProbe()")
 evidence=dict(scope="actual 004 A10 game with streamed visual terrain, no expansion of physics, software GPU",browser=browser.version,start=start,end=end,streamStart=first,streamEnd=last,fullStart=full,fullEnd=after,collisionStart=near,collisionEnd=near_after,transaction=transaction,performance=dict(scope='CI software renderer; not hardware benchmark',elapsedSeconds=elapsed,renderedFrames=end['engine']['frames']-start['engine']['frames'],observedFramesPerSecond=(end['engine']['frames']-start['engine']['frames'])/elapsed),errors=errors,console=console)
 (out/"report.json").write_text(json.dumps(evidence,indent=2))
 assert not errors,errors
 browser.close()
