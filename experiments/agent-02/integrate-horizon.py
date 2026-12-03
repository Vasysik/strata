"""Copy-only integration of A02 horizon into exact A10 playable 15595213517.
No modification of upstream game branch, physics, history, or source geometry."""
import hashlib,json,shutil,sys
from pathlib import Path
src,site,wasm=map(Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
b=json.loads((site/"build.json").read_text())
assert b["commit"]=="092cc7ec852f0d2ed19b0b22f22dd51ddc409e7d" and b["actualBuildingPlans"]==63 and b["canonicalWorld"] is False
assert b["sourceCommits"]["A02"]=="f32ba3a80a9c3495f234a351107ec29dccdf904f"
for k,v in b["assets"].items():assert sha(site/k)==v,k
def replace(s,a,c):
 assert s.count(a)==1,a
 return s.replace(a,c)
render=site/"render"
for n in ["renderer.js","records.mjs","road-surface.mjs","horizon.mjs"]:shutil.copyfile(src/n,render/n)
shutil.copyfile(wasm,render/"strata_a02.wasm")
source=site/"city-source.mjs";s=source.read_text()
s=replace(s,"export async function readAsset(path,max,expected){","export async function readAsset(path,max,expected,signal){")
s=replace(s,"fetch(url,{redirect:'error'})","fetch(url,{redirect:'error',signal})")
# Separate visual page cache using A03's existing provider and the SAME A01
# world runtime/validator. No alternate terrain generator or fake tile.
anchor=" let closed=false;\n function closure(feet,previous){"
provider=""" const visualTerrain=await openTerrainPages(new URL('./terrain/',import.meta.url),scene.sourceWorld,scene.terrainCatalogSha256);
 const terrainMeta=await readJSON('./terrain/catalog.json',2000000,scene.terrainCatalogSha256);
 const [minX,minZ,maxX,maxZ]=terrainMeta.bounds;
 const roadTiles=new Set(JSON.parse(new TextDecoder().decode(roadSurface)).source_tile_hashes);
 const distance=(x,z,a,b,c,d)=>Math.hypot(Math.max(a-x,0,x-c),Math.max(b-z,0,z-d));
 const visualProvider={
  candidates(eye){
   need(!closed,'City source closed');
   const [x,,z]=eye,cx=Math.floor(x/10000),cz=Math.floor(z/10000);
   // Select whole chunk neighborhood through A01's actual integer planner.
   const window=world.window(BigInt(x),BigInt(z),6).filter(q=>Number(q.cx)>=minX&&Number(q.cx)<maxX&&Number(q.cz)>=minZ&&Number(q.cz)<maxZ);
   const covered=new Set(window.map(q=>ck(q.cx,q.cz))),out=[];
   for(const q of window){
    const req={...q,epoch:source.epoch,layer:0},hash=visualTerrain.expectedHash(req),a=Number(q.cx)*10000,b=Number(q.cz)*10000;
    const dist=distance(x,z,a,b,a+10000,b+10000);
    out.push({key:'terrain:'+hash,kind:'terrain',request:req,hash,score:dist-15000});
   }
   for(const [parcel,p] of Object.entries(plans)){
    if(!p.chunks.every(k=>covered.has(k)))continue;
    const a=p.origin[0]+p.bounds.min[0],b=p.origin[2]+p.bounds.min[2],c=p.origin[0]+p.bounds.max[0],d=p.origin[2]+p.bounds.max[2];
    const dist=distance(x,z,a,b,c,d);
    if(dist>65000)continue;
    out.push({key:'exterior:'+p.sourceHash,kind:'exterior',parcel,score:dist});
   }
   return out.sort((a,b)=>a.score-b.score||a.key.localeCompare(b.key));
  },
  async load(c,signal){
   signal.throwIfAborted();need(!closed,'City source closed');
   const spec={worldId:scene.contextId,manifest,development:{contextId:scene.contextId,sourceWorldId:scene.sourceWorld,context,wasm},records:[],atlas:baseAtlas,materialPages:[]};
   if(c.kind==='terrain'){
    const bytes=await visualTerrain.getTile(c.request,{signal});signal.throwIfAborted();
    world.verifyTile(c.request,c.hash,bytes);
    spec.records=[{kind:10,sourceHash:c.hash,bytes,near:false,renderLod:1}];
    if(roadTiles.has(c.hash))spec.roadSurface={contextId:scene.contextId,sourceWorldId:scene.sourceWorld,sha256:scene.roadSha256,bytes:roadSurface};
    return {spec,expected:[]};
   }
   const p=plans[c.parcel],base='./city-buildings/'+c.parcel+'/';
   need(c.key==='exterior:'+p.sourceHash,'Visual source identity');
   const raw=await readAsset(base+'plan.dev',p.planLength,p.planSha256,signal);codec.verifyPlan(p.sourceHash,raw);
   const exterior=p.meshes.filter(m=>m.part==='exterior');need(exterior.length>0,'Missing producer exterior');
   for(const m of exterior){
    const bytes=await readAsset(base+m.file,m.length,m.rawSha256,signal);
    codec.verifyMesh(m.hash,raw,bytes);
    spec.records.push({kind:6,schema:2,sourceHash:p.sourceHash,meshHash:m.hash,part:'exterior',bytes,source:{kind:4,schema:2,bytes:raw},near:false});
   }
   signal.throwIfAborted();
   const page=await materials.acquireForDevelopmentBuilding({sourceCitySha256:scene.citySha256,parcel:c.parcel,building:p.sourceBuilding,history:p.stateEvent});
   try{
    signal.throwIfAborted();
    spec.materialPages=[{worldId:scene.contextId,canonicalWorld:false,sourceHashes:[p.sourceHash],row:2,albedoSha256:page.profile.albedo_sha256,roughnessSha256:page.profile.roughness_sha256,albedo:page.albedo.slice(),roughness:page.roughness.slice()}];
   }finally{page.release();}
   return {spec,expected:exterior.map(m=>({...m,sourceHash:p.sourceHash}))};
  }
 };
"""
s=replace(s,anchor,provider+anchor)
s=replace(s,"origin,build,verifyAudit,roomAt,windowKey:","origin,build,verifyAudit,roomAt,visualProvider,windowKey:")
s=replace(s,"materials:materials.stats()}),close()","materials:materials.stats(),visualTerrain:visualTerrain.stats()}),close()")
source.write_text(s)
runtime=site/"city-runtime.mjs";s=runtime.read_text()
s=replace(s,"import {createRenderer} from './render/renderer.js';","import {createRenderer} from './render/renderer.js';\nimport {createHorizonStream} from './render/horizon.mjs';")
s=replace(s," let renderer,stream;"," let renderer,stream,horizon;")
s=replace(s,"backend:'webgl',landscape:true});","backend:'webgl',landscape:true,cityHorizon:true});")
s=replace(s,"  let pose=stream.first,paused=true,lastInput","  horizon=createHorizonStream(renderer,source.visualProvider);\n  let pose=stream.first,paused=true,lastInput")
s=replace(s,"  function draw(){renderer.setCamera(cameraFromA07(scene.contextId,source.origin,pose,lastInput.yaw,lastInput.pitch));}","  function draw(){const camera=cameraFromA07(scene.contextId,source.origin,pose,lastInput.yaw,lastInput.pitch);renderer.setCamera(camera);horizon.update(camera.eyeCm);}")
s=replace(s,"  draw();\n  const snapshots=","  draw();\n  // Initial source-verified visual residency is prepared in the loading menu,\n  // with the renderer paused by createDistrictStream, before any input ticks.\n  await horizon.settle();\n  const snapshots=")
s=replace(s,"pause(){paused=true;","pause(){horizon.setPlaying(false);paused=true;")
s=replace(s,"resume(){stream.check();paused=false;","resume(){stream.check();horizon.setPlaying(true);paused=false;")
s=replace(s,"draw,async auditGpu(){return stream.audit();},","draw,async auditGpu(){return stream.audit();},auditHorizon(){return horizon.audit();},")
s=replace(s,"gpuAtlasBytes:s.gpuAtlasBytes,sourceHashes:","gpuAtlasBytes:s.gpuAtlasBytes,horizon:{...horizon.stats(),frame:s.horizon??null},sourceHashes:")
s=replace(s,"dispose(){stream.close();renderer.dispose();}","dispose(){horizon.close();stream.close();renderer.dispose();}")
s=replace(s,"}catch(e){if(stream)stream.close();","}catch(e){horizon?.close();if(stream)stream.close();")
runtime.write_text(s)
app=site/"s1-app.mjs";s=app.read_text();s=replace(s,"window.STRATA_S1_GPU_AUDIT=()=>runtime.auditGpu();","window.STRATA_S1_GPU_AUDIT=()=>runtime.auditGpu();window.STRATA_S1_HORIZON_AUDIT=()=>runtime.auditHorizon();");app.write_text(s)
# Preserve upstream provenance and immutable payloads.
b["baseArtifact"]=15595213517;b["horizonRuntimeCommit"]=__import__("subprocess").check_output(["git","rev-parse","HEAD"],text=True).strip()
b["acceptance"]="A02 horizon integration candidate; actual A10 game, pending browser checks"
old=b["assets"];new={p.relative_to(site).as_posix():sha(p) for p in site.rglob("*") if p.is_file() and p.name!="build.json"}
changed=sorted(k for k in old if old[k]!=new.get(k))
assert set(changed)<=set(["render/renderer.js","render/records.mjs","render/road-surface.mjs","render/strata_a02.wasm","city-source.mjs","city-runtime.mjs","s1-app.mjs"]),changed
assert not set(old)-set(new)
b["assets"]=new;b["horizonChangedAssets"]=changed
(site/"build.json").write_text(json.dumps(b,indent=2))
print(f"Verified {len(old)} original A10 assets, changed only {changed}, added horizon.mjs; actual source/physics/material bytes unchanged")
