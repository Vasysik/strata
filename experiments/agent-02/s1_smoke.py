"""Browser evidence for actual staged producer data, not fixture geometry."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops

p=argparse.ArgumentParser()
p.add_argument("url")
p.add_argument("output",type=Path)
p.add_argument("--gpu",action="store_true")
p.add_argument("--software-webgpu",action="store_true")
args=p.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
backend="webgpu" if args.gpu else "webgl"
flags=["--enable-unsafe-swiftshader"]
if args.software_webgpu:
    flags += ["--enable-unsafe-webgpu","--use-angle=swiftshader"]

with sync_playwright() as pw:
    browser=pw.chromium.launch(args=flags)
    page=browser.new_page(viewport={"width":1312,"height":920},device_scale_factor=1)
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto(args.url+"?backend="+backend)
    page.wait_for_function("document.documentElement.dataset.ready === 'true'",timeout=60000)
    page.wait_for_function("STRATA_S1.engine.getStats().frames>=5")
    state=page.evaluate("STRATA_S1.engine.getStats()")
    assert state["depthTest"]["passed"] and state["backend"]==("WebGPU" if args.gpu else "WebGL2"),state
    assert state["gpuAtlasBytes"]==416160 and state["gpuMeshBytes"]<=8000000
    assert len(state["sourceHashes"])>1 and state["worldId"]
    assert state["triangles"]>0
    if not args.gpu:
        audit=page.evaluate("STRATA_S1.engine.auditGpu()")
        expected=page.evaluate("STRATA_S1.meta.expectedBatches")
        def key(b):
            return (b["kind"],b["sourceHash"],tuple(b["origin"]),b["count"],b["sha256"])
        assert sorted(map(key,audit["batches"]))==sorted(map(key,expected)), "actual GPU/A05 batch mismatch"
        assert audit["meshBytes"]==sum(b["count"]*28 for b in expected)
        meta=page.evaluate("STRATA_S1.meta.atlas")
        assert audit["albedoSha256"]==meta["albedoSha256"]
        assert audit["roughnessSha256"]==meta["roughnessSha256"]
        (args.output/"gpu-audit.json").write_text(json.dumps(audit,indent=2)+"\n")
        (args.output/"renderer-sources.json").write_text(json.dumps(audit["sourceCatalog"],indent=2)+"\n")
    page.screenshot(path=str(args.output/"combined-approach.png"))
    page.locator("canvas").screenshot(path=str(args.output/"culled.png"))
    baseline=browser.new_page(viewport={"width":1312,"height":920},device_scale_factor=1)
    baseline.goto(args.url+"?backend="+backend+"&cull=off")
    baseline.wait_for_function("document.documentElement.dataset.ready==='true'",timeout=60000)
    baseline.wait_for_function("STRATA_S1.engine.getStats().frames>=5")
    baseline.locator("canvas").screenshot(path=str(args.output/"unculled.png"))
    assert ImageChops.difference(Image.open(args.output/"culled.png").convert("RGB"),Image.open(args.output/"unculled.png").convert("RGB")).getbbox() is None
    baseline.close()
    assert len(Image.open(args.output/"culled.png").convert("RGB").getcolors(1000000) or [])>=8
    negative=page.evaluate("""async()=>{
      const {engine,scene,camera}=STRATA_S1;
      const errors=[];
      for(const mutate of [s=>({...s,worldId:'0'.repeat(64)}),
        s=>({...s,records:[{...s.records[0],sourceHash:'0'.repeat(64)},...s.records.slice(1)]}),
        s=>({...s,atlas:{...s.atlas,albedoSha256:'0'.repeat(64)}})]){
        try{await engine.replaceScene(mutate(scene));}catch(e){errors.push(e.message);}
      }
      try{engine.setCamera({...camera,worldId:'0'.repeat(64)});}catch(e){errors.push(e.message);}
      return errors;
    }""")
    assert len(negative)==4,negative
    page.evaluate("STRATA_S1.engine.replaceScene(STRATA_S1.scene)")
    page.wait_for_function("STRATA_S1.engine.getStats().sceneRevision===1")
    page.select_option("#quality","320")
    assert page.locator("canvas").evaluate("c=>[c.width,c.height]")==[320,180]
    page.check("#pause")
    count=page.evaluate("STRATA_S1.engine.getStats().frames")
    page.wait_for_timeout(200)
    assert page.evaluate("STRATA_S1.engine.getStats().frames")==count
    page.uncheck("#pause")
    page.wait_for_function("n=>STRATA_S1.engine.getStats().frames>=n+60",arg=count)
    # Test camera rebasing across a real tile boundary, without inventing physics.
    crosses=page.evaluate("""()=>{
      const {engine,meta,camera}=STRATA_S1;
      const keys=meta.records.filter(r=>r.kind===10).map(r=>r.path.match(/tile-(-?\d+)-(-?\d+)\.c1$/).slice(1).map(Number));
      const key=keys.find(([x,z])=>keys.some(([a,b])=>a===x+1&&b===z));
      if(!key)return null;
      const [x,z]=key,y=camera.eyeCm[1],edge=(x+1)*10000;
      engine.setCamera({...camera,eyeCm:[edge-1,y,z*10000+5000]});
      return {edge,y,z:z*10000+5000};
    }""")
    assert crosses
    page.wait_for_function("STRATA_S1.engine.getStats().camera[0]===String("+str(crosses["edge"]-1)+")")
    page.evaluate("p=>STRATA_S1.engine.setCamera({...STRATA_S1.camera,eyeCm:[p.edge+1,p.y,p.z]})",crosses)
    page.wait_for_function("STRATA_S1.engine.getStats().camera[0]===String("+str(crosses["edge"]+1)+")")
    page.screenshot(path=str(args.output/"chunk-crossing.png"))
    page.click("#reset")
    if page.locator("#trace").is_enabled():
        page.check("#trace")
        page.locator("#route").evaluate("e=>{e.value=Math.floor(Number(e.max)/2);e.dispatchEvent(new Event('input'));}")
        page.wait_for_timeout(200)
        page.screenshot(path=str(args.output/"recorded-controller-trace.png"))
    result=page.evaluate("STRATA_S1.engine.getStats()")
    samples=result.pop("frameSamples")[-60:]
    assert samples
    result.update({"browser":browser.version,"negative":negative,"cullingPixelsEqual":True,
                   "frameP50Ms":sorted(v[0] for v in samples)[len(samples)//2],
                   "frameP95Ms":sorted(v[0] for v in samples)[int((len(samples)-1)*.95)],
                   "softwareWebGPURequested":args.software_webgpu,"pageErrors":errors,
                   "scope":"render-only producer scene; no claim of live physics or reference hardware"})
    assert not errors,errors
    (args.output/"metrics.json").write_text(json.dumps(result,indent=2)+"\n")
    browser.close()
