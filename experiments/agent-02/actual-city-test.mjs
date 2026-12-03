import {createRenderer} from "./renderer.js";
import {loadScene} from "./scene-loader.mjs";
const need=(v,m)=>{if(!v)throw Error(m);};
const norm=o=>JSON.stringify({...o,tileHashes:Object.fromEntries(Object.entries(o.tileHashes).sort())});
function catalog(s,near=false){
 const r=s.records.filter(x=>!near||x.near!==false);
 return {domain:"DEV-CITY-v1",canonicalWorld:false,contextId:s.development.contextId,terrainWorldId:s.development.sourceWorldId,
 planHashes:[...new Set(r.filter(x=>x.kind===6).map(x=>x.sourceHash))].sort(),
 tileHashes:Object.fromEntries(r.filter(x=>x.kind===10).map(x=>{const d=new DataView(x.bytes.buffer,x.bytes.byteOffset,x.bytes.byteLength);return [[d.getBigInt64(34,true),d.getBigInt64(42,true)].join(","),x.sourceHash];}))};
}
function verify(a,s,meta){
 need(norm(a.sourceCatalog)===norm(catalog(s))&&norm(a.nearSourceCatalog)===norm(catalog(s,true)),"actual near/full catalog");
 const expected=new Map(meta.independentMeshes.map(m=>[m.meshHash,m]));
 const seen=new Set(),roads={};
 for(const b of a.batches){
  if(b.kind==="road"){need(b.domain==="A03-road-surface-v1"&&b.sourceHash===s.roadSurface.sha256&&b.materials[3]===b.count&&b.count%3===0,"road provenance/material");roads[b.terrainHash]=b.count/3;continue;}
  if(b.kind!==4)continue;
  const e=expected.get(b.meshHash);
  need(e&&!seen.has(b.meshHash)&&["sourceHash","part","count","sha256"].every(k=>e[k]===b[k])&&JSON.stringify(e.origin)===JSON.stringify(b.origin)&&JSON.stringify(e.chunk)===JSON.stringify(b.chunk)&&JSON.stringify(e.materials)===JSON.stringify(b.materials),"independent A05 GPU range "+b.meshHash);
  seen.add(b.meshHash);
 }
 need(seen.size===expected.size,"missing independent A05 range");
 need(JSON.stringify(Object.entries(roads).sort())===JSON.stringify(Object.entries(meta.roadCounts).sort()),"road face coverage");
 need(a.materialPages.length===s.materialPages.length,"GPU page count");
 for(const [i,p] of a.materialPages.entries())need(p.albedoSha256===s.materialPages[i].albedoSha256&&p.roughnessSha256===s.materialPages[i].roughnessSha256,"actual material page readback");
 const bytes=a.meshBytes+(a.materialPages.length+1)*416160;
 need(a.batches.length<=96&&a.meshBytes<=12000000&&a.materialPages.length<32,"active payload cap");
 return {bytes,meshHashes:[...seen],roads};
}
export async function begin(){
 const meta=await (await fetch(new URL("./qa-city-windows.json",import.meta.url))).json();
 const canvas=document.createElement("canvas");canvas.id="a02-city-qa";canvas.width=640;canvas.height=360;canvas.style.cssText="position:fixed;left:0;top:0;width:100vw;height:auto;z-index:9999;image-rendering:pixelated;background:black";document.body.append(canvas);
 let engine=null,generation=0,peakActive=0,peakDouble=0,priorBytes=0,priorRevision=0;
 const seen=new Set(),roads=new Map(),reports=[];
 async function step(i){
  const window=meta.windows[i],{scene,camera,meta:m}=await loadScene(new URL(window.path,import.meta.url));
  let a,stageMs=performance.now();
  if(!engine){engine=await createRenderer(canvas,{wasmUrl:new URL("./strata_a02.wasm",import.meta.url),scene,camera,backend:"webgl",landscape:true});a=await engine.auditGpu();}
  else{
   const prepared=await engine.prepareScene(scene,{generation:++generation,expectedCatalog:catalog(scene),expectedNearCatalog:catalog(scene,true)});
   verify(prepared.audit,scene,m);
   const live=await engine.auditGpu();need(live.revision===priorRevision,"prepare changed live revision");
   if(i===1){engine.abortScene(prepared.generation);const aborted=await engine.auditGpu();need(aborted.revision===priorRevision&&aborted.meshBytes===live.meshBytes,"abort changed live set");
    const again=await engine.prepareScene(scene,{generation:++generation,expectedCatalog:catalog(scene),expectedNearCatalog:catalog(scene,true)});engine.commitScene(again.generation);
   }else engine.commitScene(prepared.generation);
   engine.setCamera(camera);a=await engine.auditGpu();need(a.revision===priorRevision+1,"atomic city revision");
  }
  stageMs=performance.now()-stageMs;
  const proof=verify(a,scene,m);proof.meshHashes.forEach(h=>seen.add(h));for(const [h,n] of Object.entries(proof.roads))roads.set(h,n);
  peakActive=Math.max(peakActive,proof.bytes);peakDouble=Math.max(peakDouble,priorBytes+proof.bytes);priorBytes=proof.bytes;priorRevision=a.revision;
  await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
  const stats=engine.getStats();need(stats.ready&&stats.frames>0&&!stats.error&&stats.triangles>0,"actual draw");
  const report={window,stageMs,revision:a.revision,meshBytes:a.meshBytes,textureBytes:(a.materialPages.length+1)*416160,rangeCount:a.batches.length,nearCount:a.nearBatches.length,nearSourceCatalog:a.nearSourceCatalog,sourceCatalog:a.sourceCatalog,batches:a.batches,materialPages:a.materialPages,stats};
  reports.push(report);return report;
 }
 function finish(){
  need(seen.size===meta.meshHashes.length&&meta.meshHashes.every(h=>seen.has(h)),"all 126 real meshes");
  need(roads.size===Object.keys(meta.roadCounts).length&&Object.entries(meta.roadCounts).every(([h,n])=>roads.get(h)===n),"all actual road faces");
  const result={scope:"Actual A05 city geometry and A03 road receipts; old A06 raw pages QA-only, not revised material binding or physical route",contextId:meta.contextId,windows:reports.length,meshHashes:[...seen],roadFaces:[...roads.values()].reduce((a,b)=>a+b,0),peakActivePayload:peakActive,peakDoublePayload:peakDouble,reports};
  engine.dispose();canvas.remove();return result;
 }
 return {windows:meta.windows,step,finish};
}
