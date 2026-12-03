// Frozen 004 regression adapter ONLY. Production terrain admission belongs to A01/A03.
// A02 consumes their verified working sets via renderer.prepareScene/commitScene.
// A10 feeds the actual A07 eye; collision records stay pinned until A07/A10
// explicitly coordinate a replacement. Visual-only surrounding tiles never
// appear in the collision audit. A03 supplies immutable C1 records.
import {sha,domainHash,verifyManifest} from "./records.mjs";
const need=(ok,message)=>{if(!ok)throw Error(message);};
const floorChunk=v=>{const n=BigInt(v);return Number(n/10000n-(n<0n&&n%10000n!==0n?1n:0n));};
const keyOf=(x,z)=>x+","+z;
const hex=/^[a-f0-9]{64}$/;
const TILE_BYTES=1057, MAX_RECORDS=64, MAX_CACHE=96;
const keyOfRecord=b=>{const d=new DataView(b.buffer,b.byteOffset,b.byteLength);return keyOf(d.getBigInt64(34,true),d.getBigInt64(42,true));};
export async function loadTerrainIndex(url,signal){
 const base=new URL(url,location.href);
 const r=await fetch(base,{signal,redirect:"error"});need(r.ok&&r.body,"terrain index HTTP");
 const reader=r.body.getReader(),pieces=[];let n=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;n+=value.length;need(n<=2_000_000,"terrain index budget");pieces.push(value);}}
 finally{await reader.cancel();reader.releaseLock();}
 const raw=new Uint8Array(n);let off=0;for(const b of pieces){raw.set(b,off);off+=b.length;}
 const index=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw));
 return {index,fetchTile:async(entry,signal)=>{
  const u=new URL(entry.path,base);
  need(u.origin===base.origin&&u.pathname.startsWith(new URL(".",base).pathname),"terrain path outside package");
  const res=await fetch(u,{signal,redirect:"error"});need(res.ok&&res.body,"terrain HTTP "+res.status);
  const rd=res.body.getReader(),bytes=new Uint8Array(TILE_BYTES);let count=0;
  try{for(;;){const {done,value}=await rd.read();if(done)break;need(count+value.length<=TILE_BYTES,"terrain size");bytes.set(value,count);count+=value.length;}}
  finally{await rd.cancel();rd.releaseLock();}
  need(count===TILE_BYTES,"truncated terrain");return bytes;
 }};
}
function checkTile(b,e,manifest){
 need(b instanceof Uint8Array&&b.byteLength===TILE_BYTES&&b[0]===1&&b[1]===0,"tile length/version");
 const d=new DataView(b.buffer,b.byteOffset,b.byteLength);
 const x=d.getBigInt64(34,true),z=d.getBigInt64(42,true);
 need(keyOf(x,z)===keyOf(e.x,e.z)&&d.getUint32(50,true)===manifest.epoch&&d.getUint8(54)===1,"tile coordinate/layer/epoch");
 need(d.getBigInt64(55,true)===x*10000n&&d.getBigInt64(63,true)===0n&&d.getBigInt64(71,true)===z*10000n&&d.getUint32(79,true)===1000&&d.getUint32(83,true)===121,"tile grid");
}
function checkSeams(records){
 const tiles=new Map(records.filter(r=>r.kind===10).map(r=>[keyOfRecord(r.bytes),new DataView(r.bytes.buffer,r.bytes.byteOffset,r.bytes.byteLength)]));
 const h=(b,i)=>b.getBigInt64(87+8*i,true);
 for(const [key,a] of tiles){
  const [x,z]=key.split(",").map(Number),east=tiles.get(keyOf(x+1,z)),south=tiles.get(keyOf(x,z+1));
  for(let i=0;i<11;i++){if(east)need(h(a,i*11+10)===h(east,i*11),"x terrain seam");if(south)need(h(a,110+i)===h(south,i),"z terrain seam");}
 }
}
export async function createWorldStream({renderer,scene,index,fetchTile,radius=3,cacheLimit=MAX_CACHE}){
 need(renderer&&typeof renderer.replaceScene==="function"&&typeof fetchTile==="function","stream dependencies");
 need(Number.isInteger(radius)&&radius>=1&&radius<=3&&Number.isInteger(cacheLimit)&&cacheLimit>=49&&cacheLimit<=MAX_CACHE,"stream bounds");
 scene=structuredClone(scene);
 const manifest=await verifyManifest(scene.manifest,scene.worldId);
 need(index?.schema==="strata-a02-terrain-index-v1"&&index.worldId===manifest.worldId&&index.epoch===manifest.epoch&&Array.isArray(index.tiles)&&index.tiles.length<=100000,"terrain index identity");
 const available=new Map();
 for(const e of index.tiles){
  need(Number.isSafeInteger(e.x)&&Number.isSafeInteger(e.z)&&Math.abs(e.x)<100000000&&Math.abs(e.z)<100000000&&hex.test(e.sourceHash)&&e.path===`tiles/${e.x}_${e.z}.c1`,"terrain index entry");
  const k=keyOf(e.x,e.z);need(!available.has(k),"duplicate terrain index");available.set(k,e);
 }
 const pinned=new Map();
 for(const r of scene.records.filter(r=>r.kind===10)){
  const key=keyOfRecord(r.bytes),e=available.get(key);
  need(e&&e.sourceHash===r.sourceHash,"collision tile missing or mismatched");
  checkTile(r.bytes,e,manifest);need(await domainHash("STRATA/record/C1",Uint8Array.of(10,0),r.bytes)===r.sourceHash,"collision tile digest");
  need(!pinned.has(key),"duplicate pinned tile");pinned.set(key,r);
 }
 const buildings=scene.records.filter(r=>r.kind!==10);
 need(buildings.length&&pinned.size&&scene.records.length<=MAX_RECORDS,"collision working set");
 // Capture actual initial GPU audit, not a catalog constructed from metadata.
 const initial=await renderer.auditGpu();
 need(Object.keys(initial.sourceCatalog.tileHashes).length===pinned.size&&[...pinned].every(([k,r])=>initial.sourceCatalog.tileHashes[k]===r.sourceHash),"initial collision GPU tile identity");
 const required=new Map(initial.batches.map(b=>[JSON.stringify([b.kind,b.sourceHash,b.origin]),b]));
 const sameBatch=(a,b)=>a.count===b.count&&a.sha256===b.sha256&&JSON.stringify(a.materials)===JSON.stringify(b.materials);
 function collisionSubset(actual){
  need(actual.worldId===initial.worldId&&actual.albedoSha256===initial.albedoSha256&&actual.roughnessSha256===initial.roughnessSha256,"collision atlas changed");
  const batches=actual.batches.filter(b=>required.has(JSON.stringify([b.kind,b.sourceHash,b.origin])));
  need(batches.length===required.size&&batches.every(b=>sameBatch(b,required.get(JSON.stringify([b.kind,b.sourceHash,b.origin])))),"collision GPU range changed");
  return {...actual,batches,meshBytes:batches.reduce((n,b)=>n+b.count*28,0),sourceCatalog:structuredClone(initial.sourceCatalog)};
 }
 const cache=new Map(), metrics={requested:0,fetched:0,cacheHits:0,evicted:0,committed:0,cancelled:0,failed:0,activeTiles:pinned.size,cacheBytes:0,peakCacheBytes:0,activeRecords:scene.records.length,missing:0};
 let stopped=false,generation=0,controller=null,pending=null,running=null,applied=null,current=null,currentPromise=null;
 const stats=()=>({...metrics,cacheEntries:cache.size,center:applied,desired:current,loading:!!running});
 function cachePut(key,record){
  cache.delete(key);cache.set(key,record);
  while(cache.size>cacheLimit){cache.delete(cache.keys().next().value);metrics.evicted++;}
  metrics.cacheBytes=cache.size*TILE_BYTES;metrics.peakCacheBytes=Math.max(metrics.peakCacheBytes,metrics.cacheBytes);
 }
 async function obtain(e,signal){
  const key=keyOf(e.x,e.z);
  if(pinned.has(key))return pinned.get(key);
  if(cache.has(key)){const r=cache.get(key);cachePut(key,r);metrics.cacheHits++;return r;}
  const bytes=await fetchTile(e,signal);checkTile(bytes,e,manifest);
  need(await domainHash("STRATA/record/C1",Uint8Array.of(10,0),bytes)===e.sourceHash,"terrain source digest");
  if(signal.aborted)throw new DOMException("stale","AbortError");
  const r={kind:10,sourceHash:e.sourceHash,bytes:bytes.slice()};cachePut(key,r);metrics.fetched++;return r;
 }
 async function run(){
  while(pending&&!stopped){
   const job=pending;pending=null;controller=new AbortController();const signal=controller.signal;
   try{
    const candidates=[];let missing=0;
    for(let dz=-radius;dz<=radius;dz++)for(let dx=-radius;dx<=radius;dx++){
     const k=keyOf(job.x+dx,job.z+dz);
     if(pinned.has(k))continue;
     const e=available.get(k);if(e)candidates.push({e,d:dx*dx+dz*dz});else missing++;
    }
    candidates.sort((a,b)=>a.d-b.d||a.e.x-b.e.x||a.e.z-b.e.z);
    const capacity=MAX_RECORDS-buildings.length-pinned.size;
    need(candidates.length<=capacity,"stream window exceeds record budget");
    const rows=[];
    // Sequential prioritized requests bound in-flight payloads to one tile.
    for(const {e} of candidates){if(signal.aborted)throw new DOMException("stale","AbortError");const r=await obtain(e,signal);rows.push({...r,near:false,renderLod:Math.max(Math.abs(e.x-job.x),Math.abs(e.z-job.z))>=2?1:0});}
    if(signal.aborted||job.generation!==generation)throw new DOMException("stale","AbortError");
    const records=[...buildings,...pinned.values(),...rows];
    checkSeams(records);
    // Keep old actual GPU resources live until the replacement is verified.
    const expectedCatalog={...initial.sourceCatalog,tileHashes:Object.fromEntries(records.filter(r=>r.kind===10).map(r=>[keyOfRecord(r.bytes),r.sourceHash]))};
    const prepared=await renderer.prepareScene({...scene,records},{generation:job.generation,expectedCatalog,signal});
    try{
     if(signal.aborted||job.generation!==generation)throw new DOMException("stale","AbortError");
     collisionSubset(prepared.audit);
     renderer.commitScene(prepared.generation);
    }catch(e){renderer.abortScene(prepared.generation);throw e;}
    metrics.activeTiles=pinned.size+rows.length;metrics.activeRecords=records.length;metrics.missing=missing;metrics.committed++;
    applied=job.key;
    if(job.generation===generation)job.resolve(stats());else{metrics.cancelled++;job.resolve(null);}
   }catch(e){if(signal.aborted||job.generation!==generation||e.name==="AbortError"){metrics.cancelled++;job.resolve(null);}else{metrics.failed++;current=null;job.reject(e);}}
   finally{controller=null;}
  }
 }
 function update(camera){
  need(!stopped&&camera?.worldId===manifest.worldId&&Array.isArray(camera.eyeCm),"stream camera world");
  const x=floorChunk(camera.eyeCm[0]),z=floorChunk(camera.eyeCm[2]),key=keyOf(x,z);
  if(key===current)return currentPromise??Promise.resolve(stats());
  current=key;metrics.requested++;generation++;
  controller?.abort();
  if(pending){pending.resolve(null);metrics.cancelled++;}
  const promise=new Promise((resolve,reject)=>{pending={x,z,key,generation,resolve,reject};});
  currentPromise=promise;
  if(!running)running=run().finally(()=>{running=null;});
  return promise;
 }
 async function auditCollision(){return collisionSubset(await renderer.auditGpu());}
 return {update,auditCollision,stats,reserveGeneration(){need(!running&&!pending&&!stopped,"stream busy");return ++generation;},async idle(){await running;return stats();},async dispose(){stopped=true;controller?.abort();if(pending){pending.resolve(null);pending=null;}await running;cache.clear();metrics.cacheBytes=0;}};
}
