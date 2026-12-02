"""Actual city game visual review with ordinary mouse/keyboard input; no pose setters."""
import argparse
import functools
import hashlib
import json
import math
import threading
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright

def dump(p,d):p.write_text(json.dumps(d,indent=2)+"\n")
def need(v,m):
    if not v:raise ValueError(m)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def state(page):return page.evaluate("STRATA_S1_QA()")
def orient(page,yaw,pitch):
    # Drag mode is the normal A10 accessibility setting. Read-only feedback.
    for _ in range(12):
        s=state(page);v=s["view"]
        delta=(yaw-v["yaw"]+math.pi)%(2*math.pi)-math.pi
        if abs(delta)<.0029 and abs(pitch-v["pitch"])<.0029:return s
        dx=max(-400,min(400,round(delta/.0028)));dy=max(-250,min(250,round((v["pitch"]-pitch)/.0028)))
        box=page.locator("#view").bounding_box()
        x=box["x"]+box["width"]/2;y=box["y"]+box["height"]/2
        page.mouse.move(x,y);page.mouse.down()
        try:page.mouse.move(x+dx,y+dy,steps=6)
        finally:page.mouse.up()
        page.wait_for_function("(old)=>{const s=STRATA_S1_QA();return s.view&&s.tick>old}",arg=s["tick"],timeout=10000)
    raise RuntimeError("actual drag input failed to converge")
def capture(page,out,name,results):
    s=state(page)
    before=s["engine"]["frames"]
    page.wait_for_function("(n)=>STRATA_S1_QA().engine.frames>n+3",arg=before,timeout=10000)
    s=state(page)
    page.screenshot(path=str(out/(name+".png")))
    results[name]={"state":s,"gpu":page.evaluate("STRATA_S1_GPU_AUDIT()"),"sha256":sha(out/(name+".png"))}
    dump(out/"observations.json",results)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(SimpleHTTPRequestHandler,directory=str(a.root.resolve())))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}/"
    all_results={}
    try:
        with sync_playwright() as pw:
            browser=pw.firefox.launch(headless=False,firefox_user_prefs={"webgl.force-enabled":True})
            for name in ("original","candidate"):
                root=a.root/name;out=a.out/name;out.mkdir()
                build=json.loads((root/"build.json").read_text())
                need(all(sha(root/k)==v for k,v in build["assets"].items()),"exact game asset receipt")
                catalog=json.loads((root/"city-catalog.json").read_text())
                school=min((p for p in catalog["plans"].values() if p["use"]=="school"),key=lambda p:math.dist(p["origin"],catalog["spawn"]))
                panel=min((p for p in catalog["plans"].values() if p["use"]=="panel-nine"),key=lambda p:math.dist(p["origin"],catalog["spawn"]))
                page=browser.new_page(viewport={"width":1280,"height":720})
                errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(url+name+"/?qa=1")
                page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error')?.textContent)",timeout=120000)
                need(state(page)["ready"],"game not ready: "+page.locator("#menu").inner_text())
                page.locator('[data-tab="settings"]').click();page.locator("#dragLook").check()
                page.locator("#settings-form button",has_text="Применить").click()
                page.locator("#play").click()
                page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().feet!==null",timeout=30000)
                results={}
                capture(page,out,"street",results)
                orient(page,math.pi/2,0)
                capture(page,out,"school-facade",results)
                need(school["sourceHash"] in results["school-facade"]["gpu"]["sourceCatalog"]["planHashes"],"school absent")
                orient(page,0,0)
                # Travel south along actual road to activate next building chunk.
                start=state(page)
                page.keyboard.down("s")
                try:page.wait_for_function("(z)=>{const s=STRATA_S1_QA();return s.playing&&s.feet&&s.feet[2]>=z}",arg=209050,timeout=60000)
                finally:page.keyboard.up("s")
                page.wait_for_function("STRATA_S1_QA().engine.recoveries==='0' && STRATA_S1_QA().engine.droppedEvents==='0'")
                page.wait_for_function("(h)=>STRATA_S1_QA().engine.sourceHashes.includes(h)",arg=panel["sourceHash"],timeout=30000)
                feet=state(page)["feet"]
                need(feet[2]-start["feet"][2]>=1400,"no continuous physical travel")
                center=[panel["origin"][i]+(panel["bounds"]["min"][i]+panel["bounds"]["max"][i])/2 for i in range(3)]
                yaw=math.atan2(center[0]-feet[0],feet[2]-center[2])
                pitch=math.atan2(center[1]-feet[1]-163,math.hypot(center[0]-feet[0],center[2]-feet[2]))
                orient(page,yaw,pitch)
                capture(page,out,"panel-facade",results)
                need(panel["sourceHash"] in results["panel-facade"]["gpu"]["sourceCatalog"]["planHashes"],"panel not admitted")
                need(not errors,"page errors")
                all_results[name]=results;page.close()
            browser.close()
        for view in ("street","school-facade"):
            x,y=(all_results[k][view] for k in ("original","candidate"))
            need(x["state"]["engine"]["eyeCm"]==y["state"]["engine"]["eyeCm"],"spawn eye mismatch")
            need(abs(x["state"]["view"]["yaw"]-y["state"]["view"]["yaw"])<.003 and abs(x["state"]["view"]["pitch"]-y["state"]["view"]["pitch"])<.003,"spawn orientation mismatch")
            need(x["gpu"]["batches"]==y["gpu"]["batches"] and x["gpu"]["sourceCatalog"]==y["gpu"]["sourceCatalog"],"geometry changed")
        dump(a.out/"result.json",{"scope":"real game facade and natural terrain; panel view reached by keyboard; manual art review required",
             "sameSpawnGeometry":True,"panelReached":True,"noPoseInjection":True})
    finally:server.shutdown();server.server_close()
if __name__=="__main__":main()
