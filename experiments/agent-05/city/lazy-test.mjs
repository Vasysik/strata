// Actual lazy-read test using exact A01 WASM over an HTTP asset server.
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {createServer} from "node:http";
import {resolve,join} from "node:path";
import {openArchitectureAssets} from "./architecture-assets.mjs";
const [rootArg,codecDir]=process.argv.slice(2);
const root=resolve(rootArg);
const {openDevelopmentArchitecture}=await import("file://"+resolve(codecDir,"development.mjs"));
const idx=JSON.parse(await readFile(join(root,"architecture-asset-index.json"),"utf8"));
const ctx=new Uint8Array(await readFile(join(root,"context/context.bin")));
const wasm=new Uint8Array(await readFile(join(codecDir,"strata_web.wasm")));
const codec=await openDevelopmentArchitecture(wasm,{context:ctx,contextId:idx.contextId});
const requests=[];
const server=createServer(async(req,res)=>{
 try{
  const path=resolve(root,"."+req.url);assert(path.startsWith(root+"/"));
  const bytes=await readFile(path);requests.push(req.url);res.writeHead(200,{"Content-Type":"application/octet-stream"});res.end(bytes);
 }catch{res.writeHead(404);res.end();}
});
await new Promise(r=>server.listen(0,"127.0.0.1",r));
const base="http://127.0.0.1:"+server.address().port+"/";
let tamper=false;
async function readAsset(path,n){
 const r=await fetch(new URL(path,base));assert(r.ok);
 const b=new Uint8Array(await r.arrayBuffer());assert.equal(b.length,n);
 if(tamper)b[0]^=1;return b;
}
const entries=Object.values(idx.plans).sort((a,b)=>b.planLength-a.planLength);
const [a,b,c]=entries;
const options={contextId:idx.contextId,plans:idx.plans,codec,readAsset,base:"./buildings/",maxPlans:2,maxBytes:4*1024*1024};
const cache=openArchitectureAssets(options);
try{
 const outer=await cache.load(a.parcel,"exterior");
 assert(outer.meshes.every(m=>m.part==="exterior"));assert.equal(outer.colliders.length,0);
 assert(requests.every(x=>!x.includes("interior")&&!x.endsWith("colliders.pack")));
 const before=requests.length;
 const full=await cache.load(a.parcel,"complete");
 assert.equal(full.meshes.length,a.meshes.length);assert.equal(full.colliders.length,a.colliders.length);
 assert(requests.slice(before).every(x=>x.includes("interior")||x.endsWith("colliders.pack")));
 const warmed=requests.length;full.plan[0]^=1;
 const again=await cache.load(a.parcel,"complete");assert.equal(again.plan[0],2);assert.equal(requests.length,warmed);
 const demoted=await cache.load(a.parcel,"exterior");assert.equal(demoted.colliders.length,0);
 assert.equal(cache.stats().residentBytes,a.planLength+a.meshes.filter(m=>m.part==="exterior").reduce((n,m)=>n+m.length,0));
 await cache.load(b.parcel,"exterior");await cache.load(c.parcel,"exterior");
 assert.equal(cache.stats().residentPlans,2);assert(cache.stats().evictions>=1);
 const prev=requests.length;await cache.load(a.parcel,"complete");assert(requests.length>prev);
 const stats=cache.stats();assert(stats.peakBytes<=stats.maxBytes);
 cache.evict(a.parcel);tamper=true;await assert.rejects(cache.load(a.parcel,"complete"),/digest/);tamper=false;
 await cache.load(a.parcel,"complete");
 const foreign={...idx.plans,[a.parcel]:{...a,contextId:"0".repeat(64)}};
 const bad=openArchitectureAssets({...options,plans:foreign});await assert.rejects(bad.load(a.parcel,"complete"),/Foreign/);bad.close();
 assert.throws(()=>openArchitectureAssets({...options,contextId:"0".repeat(64)}),/context/);
 const tooSmall=openArchitectureAssets({...options,maxBytes:1});await assert.rejects(tooSmall.load(a.parcel,"complete"),/budget/);tooSmall.close();
 cache.close();assert.equal(cache.stats().residentBytes,0);await assert.rejects(cache.load(a.parcel,"exterior"),/Closed/);
 console.log(JSON.stringify({contextId:idx.contextId,actualPlans:3,outerOnly:true,promotion:true,demotion:true,eviction:true,staleContextRejected:true,tamperedRejected:true,cacheStats:stats,httpRequests:requests.length},null,2));
}finally{cache.close();codec.close();await new Promise(r=>server.close(r));}
