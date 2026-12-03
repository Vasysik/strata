"""Compare exact A10 baseline with horizon from the real physical camera.
No custom camera, screenshot overlay, player position write, or viewer."""
import argparse,hashlib,json,math,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
def main():
 p=argparse.ArgumentParser();p.add_argument("site",type=Path);p.add_argument("out",type=Path);p.add_argument("--browser",choices=["chromium","firefox"],required=True);p.add_argument("--baseline",action="store_true");a=p.parse_args()
 root=a.site.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 build=json.loads((root/"build.json").read_text());catalog=json.loads((root/"city-catalog.json").read_text())
 assert len(catalog["plans"])==63
 for k,h in build["assets"].items():assert hashlib.sha256((root/k).read_bytes()).hexdigest()==h,k
 server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f"http://127.0.0.1:{server.server_port}/"
 errors=[];external=[];shots=[];requests=[]
 def dump(n,v):(out/n).write_text(json.dumps(v,indent=2))
 try:
  with sync_playwright() as pw:
   opts={"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]} if a.browser=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}}
   browser=getattr(pw,a.browser).launch(**opts);page=browser.new_page(viewport={"width":1280,"height":720})
   page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append(r.url[len(url):]) if r.url.startswith(url) else external.append(r.url) if not r.url.startswith("blob:") else None)
   snap=lambda:page.evaluate("STRATA_S1_QA()")
   try:
    page.goto(url+"?qa=1");page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error')?.textContent)",timeout=120000)
    assert snap()["ready"],page.locator("#menu").inner_text()
    page.locator('[data-tab="settings"]').click();page.locator("#dragLook").check();page.locator("#settings-form button",has_text="Применить").click();page.locator("#play").click()
    page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>1 && Array.isArray(STRATA_S1_QA().feet)",timeout=30000)
    if not a.baseline:
     page.wait_for_function("()=>{const h=STRATA_S1_QA().engine.horizon;return h?.settled&&h?.frame?.resident===h.resident;}",timeout=180000)
     h=snap()["engine"]["horizon"];assert not h["failures"] and h["desired"]==h["resident"],h
     audit=page.evaluate("STRATA_S1_HORIZON_AUDIT()");dump("horizon-audit.json",audit)
     meshes={m["hash"]:m for p in catalog["plans"].values() for m in p["meshes"] if m["part"]=="exterior"}
     bld=[m for r in audit["resources"] for m in r["ranges"] if m["kind"]==4]
     assert len(bld)>=30 and len({m["sourceHash"] for m in bld})>=30
     assert all(m["meshHash"] in meshes and meshes[m["meshHash"]]["gpuSha256"]==m["sha256"] and m["part"]=="exterior" for m in bld)
     assert audit["meshBytes"]+audit["textureBytes"]<=40000000 and audit["resident"]<=240
    near=page.evaluate("STRATA_S1_GPU_AUDIT()");dump("near-before.json",near)
    # Same spawn/eye; physical mouse drag around the street. No camera setters.
    box=page.locator("#view").bounding_box();x,y=box["x"]+box["width"]*.45,box["y"]+box["height"]*.45
    def capture(name):
     page.wait_for_timeout(250)
     s=snap();page.screenshot(path=str(out/f"{name}.png"));shots.append(dict(name=name,feet=s["feet"],view=s["view"],engine=s["engine"]))
    capture("street-north")
    for i in range(1,16):
     before=snap()["view"]["yaw"];page.mouse.move(x,y);page.mouse.down()
     try:page.mouse.move(x+150,y,steps=6);page.wait_for_function("(v)=>Math.abs(STRATA_S1_QA().view.yaw-v)>0.01",arg=before,timeout=5000)
     finally:page.mouse.up()
     capture("street-turn-"+str(i))
    after=page.evaluate("STRATA_S1_GPU_AUDIT()");dump("near-after.json",after)
    assert near["nearSourceCatalog"]==after["nearSourceCatalog"] and near["nearBatches"]==after["nearBatches"]
    final=snap();assert final["engine"]["recoveries"]==final["engine"]["droppedEvents"]=="0"
    if not a.baseline:
     assert max(len(s["engine"]["horizon"]["frame"]["visibleFarPlans"]) for s in shots)>=3,shots
     assert len({h for s in shots for h in s['engine']['horizon']['frame']['visibleFarPlans']})>=10,'Citywide view did not expose actual far plans'
     assert all(s["engine"]["horizon"]["frame"]["resident"]<=240 for s in shots)
     # Actual resident GPU audit remains separate from collision proof.
     assert all(m["kind"]!=4 or m["meshHash"] in {m["hash"] for p in catalog["plans"].values() for m in p["meshes"]} for m in near["batches"])
    movement=None
    if not a.baseline:
     # The actual spawn is on the x=-350000 chunk boundary. After the real
     # 360-degree mouse turn, A/D travel west/east along the natural street.
     # No pose writes, no camera substitution. Hysteresis must prevent idle
     # cm drift but admit a genuine new window at 15m clearance.
     initial=snap();g0=initial["engine"]["horizon"]["generation"];assert g0==1,initial["engine"]["horizon"]
     steps=[]
     for key,target,west in [("a",-352000,True),("d",-348000,False)]:
      page.keyboard.down(key)
      try:page.wait_for_function("(q)=>{const s=STRATA_S1_QA();return s.playing&&Array.isArray(s.feet)&&(q.west?s.feet[0]<=q.target:s.feet[0]>=q.target);}",arg={"target":target,"west":west},timeout=120000)
      finally:page.keyboard.up(key)
      page.wait_for_function("()=>{const h=STRATA_S1_QA().engine.horizon;return h?.settled&&h?.frame?.resident===h.resident;}",timeout=180000)
      st=snap();h=st["engine"]["horizon"];assert not h["failures"] and h["desired"]==h["resident"],h
      assert h["evictions"]>0 and h["gpu"]["meshBytes"]+h["gpu"]["textureBytes"]<=40000000
      assert st["engine"]["recoveries"]==st["engine"]["droppedEvents"]=="0"
      audit=page.evaluate("STRATA_S1_HORIZON_AUDIT()");nearAudit=page.evaluate("STRATA_S1_GPU_AUDIT()")
      step={"feet":st["feet"],"tick":st["tick"],"horizon":h,"near":nearAudit["nearSourceCatalog"],"audit":audit}
      steps.append(step);page.screenshot(path=str(out/("moved-west.png" if west else "moved-east.png")))
     assert steps[0]["horizon"]["generation"]>g0 and steps[1]["horizon"]["generation"]>steps[0]["horizon"]["generation"],steps
     movement={"start":initial["feet"],"steps":steps}
     dump("movement.json",movement)
    assert not errors and not external,(errors,external)
    dump("result.json",dict(browser=browser.version,baseline=a.baseline,contextId=build["contextId"],shots=shots,nearUnchanged=True,movement=movement is not None,errors=errors,external=external,requests=requests))
   except Exception:
    dump("partial.json",dict(shots=shots,errors=errors,external=external,last=snap()));page.screenshot(path=str(out/"failed.png"));raise
   finally:browser.close()
 finally:server.shutdown();server.server_close()
if __name__=="__main__":main()
