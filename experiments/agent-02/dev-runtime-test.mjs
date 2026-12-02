import {createRenderer} from "./renderer.js";
import {loadScene} from "./scene-loader.mjs";
import {sha} from "./records.mjs";
const need=(v,m)=>{if(!v)throw Error(m);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const catalog=(s,near=false)=>{
 const rows=s.records.filter(r=>!near||r.near!==false);
 const plans=[...new Set(rows.filter(r=>r.kind===6||r.kind===4).map(r=>r.sourceHash))].sort();
 const tileHashes=Object.fromEntries(rows.filter(r=>r.kind===10).map(r=>{const d=new DataView(r.bytes.buffer,r.bytes.byteOffset,r.bytes.byteLength);return [[d.getBigInt64(34,true),d.getBigInt64(42,true)].join(","),r.sourceHash];}));
 return s.development?{domain:"DEV-CITY-v1",canonicalWorld:false,contextId:s.development.contextId,terrainWorldId:s.development.sourceWorldId,planHashes:plans,tileHashes}:plans.length===1?{worldId:s.worldId,planHash:plans[0],tileHashes}:{worldId:s.worldId,planHashes:plans,tileHashes};
};
const sleepFrame=()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
const check=(audit,s)=>{
 const norm=o=>JSON.stringify({...o,tileHashes:Object.fromEntries(Object.entries(o.tileHashes).sort())});
 need(norm(audit.sourceCatalog)===norm(catalog(s))&&norm(audit.nearSourceCatalog)===norm(catalog(s,true)),"actual near/full catalog");
 need(audit.meshBytes<=8000000&&audit.batches.length<=64,"GPU budget");
};
export async function testScene(name){
 const {scene,camera,meta}=await loadScene(new URL(name,import.meta.url));
 const canvas=document.createElement("canvas");canvas.id="a02-qa-canvas";canvas.width=640;canvas.height=360;
 canvas.style.cssText="position:fixed;left:0;top:0;width:100vw;height:auto;z-index:9999;image-rendering:pixelated;background:black";
 document.body.append(canvas);
 const engine=await createRenderer(canvas,{wasmUrl:new URL("./strata_a02.wasm",import.meta.url),scene,camera,backend:"webgl",landscape:true});
 await sleepFrame();
 const initial=await engine.auditGpu();check(initial,scene);
 const before=engine.getStats();need(before.frames>0&&before.ready,"actual draw");
 const result={initial,stats:before,scope:meta.qaTestOnly?"QA-only material bindings; not city acceptance":"004 immutable geometry"};
 if(!meta.qaTestOnly){
  const key=b=>[b.kind,b.sourceHash,b.origin.join(","),b.count,b.sha256].join(":");
  need(same(initial.batches.map(key).sort(),meta.expectedBatches.map(key).sort()),"004 independent GPU ranges");
  return {engine,result};
 }
 if(!scene.development){need(initial.sourceCatalog.planHashes.length===0,"C1 natural-only");return {engine,result};}
 let rejected=0,generation=0;
 const attempt=async(s,expected=catalog(s),near=catalog(s,true))=>{
  try{const p=await engine.prepareScene(s,{generation:++generation,expectedCatalog:expected,expectedNearCatalog:near});engine.abortScene(p.generation);}catch{rejected++;return;}
  throw Error("negative input accepted");
 };
 await attempt(scene,{...catalog(scene),contextId:"0".repeat(64)});
 await attempt(scene,catalog(scene),{...catalog(scene,true),planHashes:["1".repeat(64)]});
 const corrupt=structuredClone(scene);
 const record=corrupt.records.find(r=>r.kind===6);
 if(record){
  record.meshHash="0".repeat(64);await attempt(corrupt);
  const c=structuredClone(scene);c.development.colliders[0].colliderHash="0".repeat(64);await attempt(c);
  const wrong=structuredClone(scene);wrong.records.find(r=>r.kind===6).schema=1;await attempt(wrong);
  const legacy=structuredClone(scene);delete legacy.development;await attempt(legacy,{worldId:scene.worldId,planHashes:[],tileHashes:{}},{});
  need(initial.materialPages.length===2&&initial.batches.filter(b=>b.kind===4).length===2,"two actual GPU material page pairs/fixture meshes");
  for(const b of initial.batches.filter(b=>b.kind===4)){
   const stream=new Float32Array([0,0,0,1,0,0,1,0,3,0,1,0,0,1,0,0,8,1,0,0,1]);
   need(b.count===3&&b.sha256===await sha(new Uint8Array(stream.buffer)),"independent golden GPU stream");
  }
 }
 const next={...scene,records:scene.records.map(r=>({...r,near:r.kind===10?r.near===false:false,renderLod:0}))};
 const prepared=await engine.prepareScene(next,{generation:++generation,expectedCatalog:catalog(next),expectedNearCatalog:catalog(next,true)});
 check(prepared.audit,next);
 const during=await engine.auditGpu();need(during.revision===initial.revision&&during.meshBytes===initial.meshBytes,"prepare mutated live GPU");
 engine.abortScene(prepared.generation);
 const aborted=await engine.auditGpu();need(aborted.revision===initial.revision,"abort mutated revision");
 const committed=await engine.prepareScene(next,{generation:++generation,expectedCatalog:catalog(next),expectedNearCatalog:catalog(next,true)});
 engine.commitScene(committed.generation);const live=await engine.auditGpu();check(live,next);
 need(live.revision===initial.revision+1,"atomic revision");
 const remove={...scene,records:scene.records.filter(r=>r.kind===10),materialPages:[],development:{...scene.development,colliders:[]}};
 const empty=await engine.prepareScene(remove,{generation:++generation,expectedCatalog:catalog(remove),expectedNearCatalog:catalog(remove,true)});
 engine.commitScene(empty.generation);const natural=await engine.auditGpu();check(natural,remove);
 need(natural.sourceCatalog.planHashes.length===0&&natural.materialPages.length===0,"natural-only GPU set");
 result.rejected=rejected;result.prepared=prepared.audit;result.aborted=aborted;result.committed=live;result.natural=natural;
 await sleepFrame();
 return {engine,result};
}
