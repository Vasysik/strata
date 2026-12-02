"""Actual unified DEV city game browser run. Only real keyboard/mouse inputs."""
import argparse,importlib.util,json,hashlib,math,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
spec=importlib.util.spec_from_file_location("route_driver",Path(__file__).with_name("s1-smoke.py"))
driver=importlib.util.module_from_spec(spec);spec.loader.exec_module(driver)
def main():
 p=argparse.ArgumentParser();p.add_argument("site",type=Path);p.add_argument("out",type=Path);p.add_argument("--browser",choices=["chromium","firefox"],required=True);a=p.parse_args()
 root=a.site.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 def dump(n,v):(out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")
 build=json.loads((root/"build.json").read_text());catalog=json.loads((root/"city-catalog.json").read_text())
 assert build["stage"]=="dev-city-offline" and build["network"]=="offline" and build["canonicalWorld"] is False and build["contextId"]==catalog["contextId"] and build["citySha256"]==catalog["citySha256"] and build["actualBuildingPlans"]==63
 for k,h in build["assets"].items():assert hashlib.sha256((root/k).read_bytes()).hexdigest()==h,k
 route=catalog["route"];assert len(route)>100 and len({c["discoverPlan"] for c in route if "discoverPlan" in c})==2
 server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f"http://127.0.0.1:{server.server_port}/"
 errors=[];external=[];evidence=[];discoveries=[]
 try:
  with sync_playwright() as pw:
   opts={"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]} if a.browser=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}}
   browser=getattr(pw,a.browser).launch(**opts)
   ctx=browser.new_context(viewport={"width":1280,"height":720},accept_downloads=True,record_video_dir=str(out/"video"),record_video_size={"width":1280,"height":720})
   ctx.tracing.start(screenshots=True,snapshots=True,sources=True)
   page=ctx.new_page();page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:external.append(r.url) if not r.url.startswith(url) and not r.url.startswith("blob:") else None)
   snap=lambda:page.evaluate("STRATA_S1_QA()")
   capture=lambda name:page.screenshot(path=str(out/f"{name}.png"))
   try:
    page.goto(url+"?qa=1")
    page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error')?.textContent)",timeout=120000)
    assert snap()["ready"],page.locator("#menu").inner_text()
    assert snap()["contextId"]==build["contextId"] and snap()["canonicalWorld"] is False and snap()["sourceWorld"]==build["sourceWorld"]
    dump("gpu-start.json",page.evaluate("STRATA_S1_GPU_AUDIT()"));capture("menu");page.locator("#play").click();page.wait_for_function("STRATA_S1_QA().phase===1 && STRATA_S1_QA().engine.frames>0");start=snap();capture("street-start")
    def checkpoint(cp,s,hit):
     if "discoverPlan" not in cp:return
     assert hit["planHash"]==cp["discoverPlan"] and hit["room"]==cp["room"] and hit["grounded"],(cp,hit)
     current=snap();assert current["planHash"]==cp["discoverPlan"] and current["room"]==cp["room"],(cp,current)
     page.keyboard.press("f");page.wait_for_function("(h)=>STRATA_S1_QA().discoveries.includes(h)",arg=cp["discoverPlan"])
     assert page.locator("#history li").count()>0;capture("history-"+str(len(discoveries)+1));page.locator("#play").click()
     page.keyboard.press("n");text="DEV city field note "+str(len(discoveries)+1)+" <img src=x onerror=alert(1)>"
     page.locator("#note").fill(text);page.locator("#save-note").click();page.wait_for_function("(n)=>STRATA_S1_QA().notes===n",arg=len(discoveries)+1)
     assert text in page.locator("#notes").inner_text() and page.locator("#notes img").count()==0 and snap()["replicated"]==0
     discoveries.append(cp["discoverPlan"]);capture("notebook-"+str(len(discoveries)));page.locator("#play").click()
    driver.drive_route(page,route,snap,capture,evidence,out,on_checkpoint=checkpoint)
    final=snap();assert len(evidence)==len(route) and len(set(discoveries))==2 and final["notes"]==2 and final["replicated"]==0 and final["engine"]["recoveries"]==final["engine"]["droppedEvents"]=="0"
    assert final["tick"]>start["tick"] and final["room"] is None
    trace=page.evaluate("STRATA_S1_TRACE()");assert not trace["overflow"] and len(trace["samples"])>100
    assert all(x["tick"]<y["tick"] for x,y in zip(trace["samples"],trace["samples"][1:]))
    assert set(discoveries)<=set(s["planHash"] for s in trace["samples"])
    assert all(math.dist(x["feet"],y["feet"])<=100+20*(y["tick"]-x["tick"]) for x,y in zip(trace["samples"],trace["samples"][1:])),"Discontinuous actual player"
    stream=page.evaluate("STRATA_S1_STREAM()");assert stream["commits"]>=2 and not stream["error"] and len(stream["proofs"])==stream["commits"]
    dump("stream-evidence.json",stream);dump("gpu-end.json",page.evaluate("STRATA_S1_GPU_AUDIT()"));dump("route-trace.json",trace);capture("street-end")
    if build.get("transportArtifact"):
     assert stream["horizon"] and not stream["horizon"]["failures"],stream["horizon"]
     page.wait_for_function("STRATA_CITY_PERFORMANCE().horizon.settled",timeout=120000)
     horizon=page.evaluate("STRATA_CITY_HORIZON()")
     assert horizon["resident"]>0 and horizon["meshBytes"]+horizon["textureBytes"]<=40000000
     assert any(v["kind"]==4 for r in horizon["resources"] for v in r["ranges"]), "No actual far exterior"
     assert any(v["kind"]=="road" for r in horizon["resources"] for v in r["ranges"]), "No actual transport ranges"
     assert any(p["transport"] for p in stream["proofs"]), "No actual near transport readback"
     dump("horizon-audit.json",horizon);dump("performance.json",page.evaluate("STRATA_CITY_PERFORMANCE()"));capture("horizon")
    page.keyboard.press("n")
    with page.expect_download() as dl:page.locator("#export").click()
    dl.value.save_as(str(out/"signed-notebook.json"))
    exported=json.loads((out/"signed-notebook.json").read_text());assert exported["contextId"]==build["contextId"] and exported["sourceWorld"]==build["sourceWorld"] and exported["canonicalWorld"] is False and exported["replicated"]==0
    assert {n["frameHex"] for n in exported["notes"]}=={n["frameHex"] for n in final["signed"]}
    page.reload();page.wait_for_function("STRATA_S1_QA().ready",timeout=120000);page.locator('[data-tab="notebook"]').click()
    assert snap()["notes"]==2 and {n["frameHex"] for n in snap()["signed"]}=={n["frameHex"] for n in final["signed"]} and snap()["replicated"]==0
    capture("notebook-reloaded");page.bring_to_front();page.locator('[data-tab="settings"]').click();page.locator("#dragLook").check();page.locator("#settings-form button",has_text="Применить").click();page.locator("#play").click()
    page.wait_for_function("STRATA_S1_QA().phase===1 && STRATA_S1_QA().playing");before=snap()["view"]["yaw"];box=page.locator("#view").bounding_box();x,y=box["x"]+box["width"]*.5,box["y"]+box["height"]*.5
    page.mouse.move(x,y);page.mouse.down()
    try:page.mouse.move(x+100,y,steps=8);page.wait_for_function("(v)=>Math.abs(STRATA_S1_QA().view.yaw-v)>0.01",arg=before,timeout=5000)
    finally:page.mouse.up()
    after=snap();assert abs(after["engine"]["yawCd"]-round(after["view"]["yaw"]*18000/math.pi))<=1
    capture("settings-mouse");assert not errors and not external,(errors,external)
    dump("result.json",{"browser":a.browser,"contextId":build["contextId"],"citySha256":build["citySha256"],"buildSha256":hashlib.sha256((root/"build.json").read_bytes()).hexdigest(),"waypoints":len(evidence),"discoveredPlans":discoveries,"start":start,"end":final,"notesReload":True,"windowCommits":stream["commits"],"errors":errors,"external":external,"actualPhysicalRouteAccepted":True})
   finally:
    try:dump("last-state.json",snap());dump("last-stream.json",page.evaluate("STRATA_S1_STREAM()"));dump("heartbeat.json",page.evaluate("STRATA_S1_HEARTBEAT()"));dump("partial-trace.json",page.evaluate("STRATA_S1_TRACE()"));dump("waypoints.json",evidence);capture("last-state")
    except Exception:pass
    (out/"ui-status.txt").write_text(page.locator("#menu").inner_text())
    dump("errors.json",errors);ctx.tracing.stop(path=str(out/"trace.zip"));ctx.close();browser.close()
 finally:server.shutdown();server.server_close()
if __name__=="__main__":main()
