"""Bind district pages to the real A10 runtime in a separate render-only candidate.

The 004 baseline is kept byte-exact. No renderer/physics generator or viewer.
The staged A10 runtime bridge is a proposed integration patch, not an edit to
A10's branch; production adoption requires its owner's review.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

def need(ok,message):
    if not ok:
        raise ValueError(message)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def doc(p):
    return json.loads(p.read_bytes())

def put(p,d):
    p.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")

def stage(original,package,out):
    base=doc(original/"build.json")
    need(base["commit"]=="e999197905f8b03193042ae8600257567bc104c4","exact A10 baseline")
    need(all(sha(original/k)==v for k,v in base["assets"].items()),"A10 original asset hashes")
    need(all(sha(original/"legacy"/k)==v for k,v in base["legacy"]["files"].items()),"A10 legacy asset hashes")
    original_hashes={p.relative_to(original).as_posix():sha(p) for p in original.rglob("*") if p.is_file()}
    index=doc(package/"district-materials.json")
    scene=doc(original/"scene.json")
    need(index["world"]==scene["world"]==base["world_id"],"same-world visual overlay")
    plan=next(p for p in index["bindings"] if p["source_hash"]==scene["planHash"])
    need((plan["building"],plan["parcel"],plan["history"])==(scene["building"],scene["parcel"],scene["history"]),"same-plan visual overlay")
    profile=next(p for p in index["profiles"] if p["parcel"]==plan["parcel"])
    shutil.copytree(original,out)
    shutil.copytree(package,out/"district")
    scene["districtMaterials"]={"sha256":sha(package/"district-materials.json"),"scope":"render-only successor regression"}
    scene["materials"]["atlasHash"]=profile["albedo_sha256"]
    put(out/"scene.json",scene)
    runtime=out/"runtime.mjs"
    src=runtime.read_text()
    marker=" // Initial backend explicitly WebGL2; no canvas replacement during pointer lock."
    need(src.count(marker)==1 and src.count("dispose(){renderer.dispose();}")==1,"exact A10 runtime insertion anchors")
    hook=""" // A06 proposed streamed lot binding; no canonical changes.
 const district=await openDistrictMaterials(new URL('./district/district-materials.json',import.meta.url),{worldId:physics.worldId,indexSha256:scene.districtMaterials.sha256,maxPages:8});
 const materialPage=await district.acquireForPlan({worldId:physics.worldId,sourceHash:physics.plan.sourceHash,parcel:physics.parcel,history:physics.history});
 need(materialPage.plan.building===physics.building,'A06 district building identity');
 renderScene.atlas=materialPage.atlas;
"""
    src="import {openDistrictMaterials} from './district/district-materials.mjs';\n"+src.replace(marker,hook+marker)
    src=src.replace("dispose(){renderer.dispose();}","dispose(){renderer.dispose();materialPage.release();}")
    src=src.replace("}catch(e){renderer.dispose();throw e;}","}catch(e){renderer.dispose();materialPage.release();throw e;}")
    runtime.write_text(src)
    # Keep original A02/A05/A07/A09 bytes; replace only A10 composition metadata
    # and runtime hook in this separate candidate. No 004/public build rewrite.
    changed=[k for k,v in original_hashes.items() if sha(out/k)!=v]
    need(set(changed)=={"runtime.mjs","scene.json"},"unexpected original game mutation")
    base["stage"]="district-material-render-regression"
    base["acceptance"]="A06 candidate; original full S1 gates unchanged"
    base["district_materials"]=scene["districtMaterials"]
    base["assets"]={p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob("*")) if p.is_file() and p.name!="build.json" and "legacy" not in p.relative_to(out).parts}
    put(out/"build.json",base)
    need(all(sha(original/k)==v for k,v in original_hashes.items()),"frozen baseline changed")
    print("A10 composition overlay:",profile["albedo_sha256"],"changed original files:",changed,"plus separate build receipt")

def smoke(root,evidence):
    from playwright.sync_api import sync_playwright
    from PIL import Image,ImageChops
    evidence.mkdir(parents=True,exist_ok=False)
    base="http://127.0.0.1:8086/"
    log=(evidence/"http.log").open("w")
    proc=subprocess.Popen([sys.executable,"-m","http.server","8086","--bind","127.0.0.1","--directory",str(root)],stdout=log,stderr=log)
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen(base,timeout=1) as r:
                    if r.status==200:break
            except OSError:
                time.sleep(.1)
        else:raise RuntimeError("local server unavailable")
        results={}
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
            for name in ("regression","candidate"):
                page=browser.new_page(viewport={"width":1280,"height":800})
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(base+name+"/?qa=1")
                page.wait_for_function("window.STRATA_S1_QA && STRATA_S1_QA().ready",timeout=60000)
                scene=doc(root/name/"scene.json")
                audit=page.evaluate("window.STRATA_S1_GPU_AUDIT()")
                need(audit["worldId"]==scene["world"] and audit["sourceCatalog"]["planHash"]==scene["planHash"],"actual game GPU world/plan")
                need(audit["albedoSha256"]==scene["materials"]["atlasHash"],"actual GPU bound atlas")
                if name=="candidate":
                    cache=page.evaluate("""async ({world,sha,planHash,parcel,history})=>{
                      const {openDistrictMaterials}=await import('./district/district-materials.mjs');
                      const api=await openDistrictMaterials('./district-materials.json',{worldId:world,indexSha256:sha,maxPages:2});
                      const check=(v,m)=>{if(!v)throw Error(m)};
                      const reject=async f=>{try{await f()}catch{return true}return false};
                      const ids=api.profileIds();
                      const a=await api.acquireForPlan({worldId:world,sourceHash:planHash,parcel,history});
                      const other=ids.find(x=>x!==parcel),p=api.profile(other);
                      const b=await api.acquireLot(other,p.history);
                      const third=ids.find(x=>x!==parcel&&x!==other);
                      check(await reject(()=>api.acquireLot(third,api.profile(third).history)),'leased budget not enforced');
                      b.release();
                      const c=await api.acquireLot(third,api.profile(third).history);
                      check(api.stats().pages===2&&api.stats().evictions===1,'bounded eviction');
                      c.release();a.release();
                      check(await reject(()=>api.acquireLot(parcel,'0'.repeat(64))),'history mismatch accepted');
                      check(await reject(()=>api.acquireForPlan({worldId:world,sourceHash:'0'.repeat(64),parcel,history})),'unknown plan accepted');
                      check(await reject(()=>openDistrictMaterials('./district-materials.json',{worldId:world,indexSha256:'0'.repeat(64)})),'bad index hash accepted');
                      const tampered=await openDistrictMaterials('./district-materials.json',{worldId:world,indexSha256:sha,maxPages:1,fetcher:async(url,opt)=>{
                        const r=await fetch(url,opt);
                        if(String(url).endsWith('/albedo.rgba')){const bytes=new Uint8Array(await r.arrayBuffer());bytes[0]^=1;return new Response(bytes);}
                        return r;
                      }});
                      check(await reject(()=>tampered.acquireLot(parcel,history)),'tampered atlas accepted');
                      const all=[];
                      for(const id of ids){const lease=await api.acquireLot(id,api.profile(id).history);all.push({id,bytes:lease.albedo.length+lease.roughness.length});lease.release();}
                      return {all,stats:api.stats(),negativeControls:5};
                    }""",dict(world=scene["world"],sha=scene["districtMaterials"]["sha256"],planHash=scene["planHash"],parcel=scene["parcel"],history=scene["history"]))
                    need(len(cache["all"])>=2 and cache["stats"]["pages"]<=2 and cache["stats"]["reservedBytes"]<=832320,"actual cache bound")
                    put(evidence/"cache.json",cache)
                page.locator("#play").click()
                page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>2 && STRATA_S1_QA().feet!==null",timeout=30000)
                start=page.evaluate("STRATA_S1_QA()")
                page.locator("#view").screenshot(path=str(evidence/(name+"-spawn.png")))
                page.keyboard.down("w")
                try:
                    page.wait_for_function("(feet)=>{const s=STRATA_S1_QA();return s.playing&&s.feet&&Math.hypot(s.feet[0]-feet[0],s.feet[2]-feet[2])>=100}",arg=start["feet"],timeout=20000)
                finally:
                    page.keyboard.up("w")
                end=page.evaluate("STRATA_S1_QA()")
                need(end["engine"]["recoveries"]=="0" and end["engine"]["droppedEvents"]=="0" and end["tick"]>start["tick"],"actual keyboard movement")
                page.locator("#view").screenshot(path=str(evidence/(name+"-walk.png")))
                need(not errors,"page errors "+str(errors))
                results[name]={"start":start,"end":end,"gpu":audit}
                put(evidence/"game-comparison.json",results)
                page.close()
            browser.close()
        a,b=(results[n] for n in ("regression","candidate"))
        need(a["gpu"]["batches"]==b["gpu"]["batches"] and a["gpu"]["sourceCatalog"]==b["gpu"]["sourceCatalog"],"actual GPU geometry changed")
        need(a["gpu"]["albedoSha256"]!=b["gpu"]["albedoSha256"],"candidate atlas not used")
        need(a["start"]["engine"]["eyeCm"]==b["start"]["engine"]["eyeCm"],"spawn camera differs")
        with Image.open(evidence/"regression-spawn.png") as x,Image.open(evidence/"candidate-spawn.png") as y:
            x,y=x.convert("RGB"),y.convert("RGB")
            need(x.size==y.size,"canvas size")
            changed=sum(v!=(0,0,0) for v in ImageChops.difference(x,y).getdata())/(x.width*x.height)
        need(changed>0,"new atlas produces no visible change at spawn")
        put(evidence/"result.json",dict(pass_=True,scope="actual A10 same-world renderer/physics, short keyboard regression only",
             world=a["gpu"]["worldId"],sameGeometry=True,changedPixelFraction=changed,actualPlans=1,fullRoute="not tested"))
    finally:
        proc.terminate();proc.wait();log.close()

if __name__=="__main__":
    mode,*args=sys.argv[1:]
    paths=[Path(a).resolve() for a in args]
    if mode=="stage":stage(*paths)
    elif mode=="smoke":smoke(*paths)
    else:raise ValueError("mode")
