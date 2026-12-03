"""Actual browser acceptance for immutable 004 preview package."""
import json,sys,threading,hashlib
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from playwright.sync_api import sync_playwright
root,out=map(Path,sys.argv[1:]);root=root.resolve();out.mkdir(parents=True,exist_ok=True)
prefix="strata/" if (root/"strata/preview/004").is_dir() else ""
pkg=root/prefix/"preview/004"
receipt=json.loads((pkg/"package.json").read_text())
for name,h in receipt["files"].items():assert hashlib.sha256((pkg/name).read_bytes()).hexdigest()==h,name
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/{prefix}preview/004/"
try:
 with sync_playwright() as pw:
  for name in ["chromium","firefox"]:
   kwargs={"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]} if name=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}}
   browser=getattr(pw,name).launch(**kwargs);p=browser.new_page(viewport={"width":1440,"height":920},device_scale_factor=1)
   errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
   p.goto(url)
   try:
    p.wait_for_function("window.PREVIEW !== undefined",timeout=60000)
    assert p.evaluate("window.PREVIEW.ready === true"),p.evaluate("window.PREVIEW.error")
   except Exception:
    print(name,"startup error",errors,p.locator("#error").inner_text())
    p.screenshot(path=str(out/(name+"-startup-failure.png")))
    raise
   p.wait_for_function("PREVIEW.stats().frames>3")
   before=p.evaluate("PREVIEW.stats()");assert before["triangles"]==16120 and before["totalChunks"]==6,before
   p.screenshot(path=str(out/(name+"-exterior.png")))
   cam=p.evaluate("PREVIEW.camera()");box=p.locator("canvas").bounding_box()
   p.mouse.move(box["x"]+300,box["y"]+220);p.mouse.down();p.mouse.move(box["x"]+440,box["y"]+260,steps=6);p.mouse.up()
   p.wait_for_function("JSON.stringify(PREVIEW.camera())!=="+json.dumps(json.dumps(cam,separators=(",",":"))))
   p.click("#front");p.wait_for_timeout(300);p.screenshot(path=str(out/(name+"-entrance.png")))
   for facade in ["back","left","right"]:
    p.click("#"+facade);p.wait_for_timeout(100)
   p.click("#reset")
   p.mouse.move(box["x"]+300,box["y"]+220);zoom=p.evaluate("PREVIEW.camera()");p.mouse.wheel(0,-120)
   p.wait_for_function("JSON.stringify(PREVIEW.camera())!=="+json.dumps(json.dumps(zoom,separators=(",",":"))))
   for level in range(-1,10):
    p.select_option("#floor",str(level));p.wait_for_function("PREVIEW.visible()>0")
    assert p.locator("#floorplan").get_attribute("src").endswith("floor-"+str(level)+".svg")
   p.select_option("#floor","1");p.wait_for_function("PREVIEW.stats().triangles>0 && PREVIEW.stats().triangles<16120")
   assert p.locator("#walls").is_checked() and not p.locator("#ground").is_checked()
   p.screenshot(path=str(out/(name+"-interior.png")))
   n=p.evaluate("PREVIEW.visible()");p.uncheck("#walls");p.wait_for_function("PREVIEW.visible()>"+str(n))
   p.check("#walls");p.check("#portals");p.wait_for_function("document.querySelectorAll('#overlay circle').length>0")
   p.screenshot(path=str(out/(name+"-portals.png")))
   p.select_option("#portal",index=1);p.wait_for_function("document.querySelector('#portal-info').textContent.includes('ID ')")
   p.click("#whole");p.click("#stairs");p.wait_for_function("PREVIEW.stats().triangles>0 && PREVIEW.stats().triangles<16120")
   p.screenshot(path=str(out/(name+"-stairs.png")))
   audit=p.evaluate("PREVIEW.gpu()");assert audit==p.evaluate("PREVIEW.audit"),"GPU bytes changed in inspection"
   assert not errors,errors
   (out/(name+"-gpu.json")).write_text(json.dumps(audit,indent=2))
   p.goto(url+"terrain/");p.wait_for_function("window.preview?.snapshot().world === '"+receipt["worldId"]+"'")
   p.click('[data-layer="water"]');p.click('[data-layer="height"]');p.click('[data-surface="1"]');p.screenshot(path=str(out/(name+"-terrain.png")))
   p.click("#parcel");p.click('[data-layer="delta"]');assert p.evaluate("preview.snapshot().delta[2]")==45
   p.screenshot(path=str(out/(name+"-engineering.png")))
   p.goto(url+"history/");p.wait_for_function("document.querySelectorAll('#eras button').length===7")
   assert receipt["worldId"] in p.locator("#world").inner_text()
   p.click('#eras button[data-epoch="0"]');p.click("#selected");p.wait_for_function("document.querySelector('#epoch').value==='6'")
   assert p.locator("#dag [data-event]").count()==38 and p.locator("#dag [data-edge]").count()==47
   p.click("#natural");p.click("#surface");p.click("#delta");p.screenshot(path=str(out/(name+"-history.png")))
   assert not errors,errors
   browser.close()
   print(name,"PASS: exact GPU audit, camera, facade, floor, walls, portals, stairs, terrain/history")
finally:server.shutdown();server.server_close()
