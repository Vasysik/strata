"""Actual A10 pointer/keyboard visual diagnostic; historical blank-start FAIL retained."""
import hashlib
import json
import math
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from PIL import Image,ImageChops
from playwright.sync_api import sync_playwright

def require(ok,msg):
    if not ok:raise ValueError(msg)

def dump(p,d):
    p.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")

def state(page):
    return page.evaluate("STRATA_S1_QA()")

def wait_frames(page,n=3):
    previous=state(page)["engine"]["frames"]
    page.wait_for_function("n=>STRATA_S1_QA().engine.frames>n",arg=previous+n,timeout=10000)

def orient(page,yaw,pitch):
    # Actual Playwright mouse motion only, feedback from read-only A10 evidence.
    for _ in range(6):
        page.mouse.move(640,400)
        wait_frames(page)
        v=state(page)["view"]
        dx=round(((yaw-v["yaw"]+math.pi)%(2*math.pi)-math.pi)/.0028)
        dy=round((v["pitch"]-pitch)/.0028)
        dx=max(-500,min(500,dx))
        dy=max(-380,min(380,dy))
        page.mouse.move(640+dx,400+dy,steps=1)
        wait_frames(page)
        v=state(page)["view"]
        if abs((v["yaw"]-yaw+math.pi)%(2*math.pi)-math.pi)<=.0029 and abs(v["pitch"]-pitch)<=.0029:
            return v
    raise ValueError("actual pointer input did not converge: "+str(state(page)["view"]))

def main():
    root,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
    out.mkdir(parents=True,exist_ok=False)
    with (out/"http.log").open("w") as log:
        proc=subprocess.Popen([sys.executable,"-m","http.server","8087","--bind","127.0.0.1","--directory",str(root)],stdout=log,stderr=log)
        try:
            for _ in range(60):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8087/",timeout=1) as r:
                        if r.status==200:break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("HTTP unavailable")
            results={}
            with sync_playwright() as pw:
                browser=pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
                for name in ("regression","candidate"):
                    page=browser.new_page(viewport={"width":1280,"height":800})
                    errors=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(f"http://127.0.0.1:8087/{name}/?qa=1")
                    page.wait_for_function("window.STRATA_S1_QA&&STRATA_S1_QA().ready",timeout=60000)
                    audit=page.evaluate("STRATA_S1_GPU_AUDIT()")
                    scene=json.loads((root/name/"scene.json").read_text())
                    require(audit["albedoSha256"]==scene["materials"]["atlasHash"],"actual bound atlas")
                    page.locator("#play").click()
                    page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().view && STRATA_S1_QA().feet!==null",timeout=30000)
                    wait_frames(page)
                    initial=state(page)
                    page.locator("#view").screenshot(path=str(out/(name+"-initial.png")))
                    locked=page.evaluate("document.pointerLockElement===document.querySelector('#view')")
                    require(locked,"actual desktop pointer lock required")
                    # Face actual eastward approach and tilt toward the ground.
                    # This is not a camera teleport or a fix of the initial bug.
                    v=orient(page,math.pi/2,-.25)
                    before=state(page)
                    page.locator("#view").screenshot(path=str(out/(name+"-oriented.png")))
                    page.keyboard.down("w")
                    try:
                        page.wait_for_function("(feet)=>{const s=STRATA_S1_QA();return s.playing&&s.feet&&Math.hypot(s.feet[0]-feet[0],s.feet[2]-feet[2])>=100}",arg=before["feet"],timeout=20000)
                    finally:page.keyboard.up("w")
                    after=state(page)
                    page.locator("#view").screenshot(path=str(out/(name+"-walk.png")))
                    require(after["engine"]["recoveries"]=="0" and after["engine"]["droppedEvents"]=="0" and not errors,"real input regression")
                    results[name]=dict(initial=initial,oriented=before,walk=after,gpu=audit,view=v)
                    dump(out/"observations.json",results)
                    page.close()
                browser.close()
            a,b=(results[n] for n in ("regression","candidate"))
            require(a["gpu"]["batches"]==b["gpu"]["batches"] and a["gpu"]["sourceCatalog"]==b["gpu"]["sourceCatalog"],"geometry differs")
            require(a["oriented"]["engine"]["eyeCm"]==b["oriented"]["engine"]["eyeCm"],"eye differs")
            require(all(abs(a["view"][k]-b["view"][k])<1e-8 for k in ("yaw","pitch")),"angles differ")
            with Image.open(out/"regression-oriented.png") as x,Image.open(out/"candidate-oriented.png") as y:
                x,y=x.convert("RGB"),y.convert("RGB")
                require(x.size==y.size,"canvas size")
                box=(100,100,x.width-100,x.height-100)
                x,y=x.crop(box),y.crop(box)
                colors=[len(i.getcolors(maxcolors=1000000) or []) for i in (x,y)]
                fraction=sum(v!=(0,0,0) for v in ImageChops.difference(x,y).getdata())/(x.width*x.height)
            result=dict(scope="same real A10 game with actual mouse input; not full-route or dense city acceptance",
                        originalBlankStartGate="FAIL retained from 46780585231",
                        orientedColors=colors,changedPixelFraction=fraction,actualGpu=True,
                        sameGeometry=True,sameCamera=True,pass_=min(colors)>8 and fraction>.001)
            dump(out/"result.json",result)
            print(json.dumps(result),flush=True)
            require(result["pass_"],"oriented material visual gate failed")
        finally:proc.terminate();proc.wait()

if __name__=="__main__":main()
