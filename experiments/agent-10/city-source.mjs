// Consumer of exact A05 records, A01 DEV validator, A03 pages and A06 material pages.
// All windows are actual complete chunk/plan closures. No world generation.
import {openWorldRuntime,createChunkStream} from './terrain/world-stream.mjs';
import {openTerrainPages} from './terrain/terrain-stream.mjs';
import {openDevelopmentArchitecture} from './render/development.mjs';
import {openDevelopmentCityMaterials} from './materials/district-materials.mjs';
import {sha,verifyManifest,hex} from './render/records.mjs';
const need=(v,m)=>{if(!v)throw Error(m);};
const id=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
export async function readAsset(path,max,expected){
 const url=new URL(path,import.meta.url),base=new URL('.',import.meta.url);
 need(url.origin===base.origin&&url.pathname.startsWith(base.pathname)&&!url.search&&!url.hash,'Asset outside package');
 const r=await fetch(url,{redirect:'error'});need(r.ok&&r.body,'Missing '+path);
 const rd=r.body.getReader(),parts=[];let n=0;
 try{for(;;){const {done,value}=await rd.read();if(done)break;n+=value.length;need(n<=max,'Oversized '+path);parts.push(value);}}
 finally{await rd.cancel();rd.releaseLock();}
 const b=new Uint8Array(n);let off=0;for(const p of parts){b.set(p,off);off+=p.length;}
 if(expected)need(id(expected)&&await sha(b)===expected,'Digest mismatch '+path);
 return b;
}
export async function readJSON(path,max,digest){return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(await readAsset(path,max,digest)));}
const ck=(x,z)=>x+','+z;
const kcmp=(a,b)=>a.localeCompare(b);
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const normalized=c=>({domain:c.domain,canonicalWorld:c.canonicalWorld,contextId:c.contextId,terrainWorldId:c.terrainWorldId,planHashes:[...c.planHashes].sort(),tileHashes:Object.fromEntries(Object.entries(c.tileHashes).sort(([a],[b])=>kcmp(a,b)))});
const matches=(p,r,o)=>p.every((v,i)=>v>=r.min[i]+o[i]&&v<r.max[i]+o[i]);
export async function openCitySource(scene){
 need(scene.stage==='dev-city-offline'&&scene.canonicalWorld===false&&id(scene.contextId)&&id(scene.sourceWorld)&&scene.contextId!==scene.sourceWorld,'Explicit development package required');
 const [catalog,manifest,context,devManifest,generator,parameters,grammar,wasm,roadSurface]=await Promise.all([
  readJSON('./city-catalog.json',8*1024*1024,scene.catalogSha256),
  readAsset('./manifest.bin',160,scene.sourceManifestSha256),
  readAsset('./context.bin',232,scene.descriptorSha256),
  readAsset('./dev-manifest.bin',160,scene.devManifestSha256),
  readAsset('./generator.txt',2*1024*1024),readAsset('./params.txt',2*1024*1024),
  readAsset('./grammar.txt',2*1024*1024,scene.grammarSha256),
  readAsset('./terrain/strata_web.wasm',16*1024*1024,scene.codecWasmSha256),
  readAsset('./road-surface.json',2*1024*1024,scene.roadSha256)
 ]);
 const source=await verifyManifest(manifest,scene.sourceWorld);
 need(catalog.schema==='strata-a10-dev-city-intake-v1'&&catalog.canonicalWorld===false&&catalog.contextId===scene.contextId&&catalog.sourceWorld===scene.sourceWorld&&catalog.citySha256===scene.citySha256&&catalog.grammarSha256===scene.grammarSha256&&catalog.descriptorSha256===scene.descriptorSha256,'City/grammar/context receipt');
 need(hex(context.subarray(8,168))===hex(manifest)&&hex(context.subarray(168,200))===scene.citySha256&&hex(context.subarray(200,232))===scene.grammarSha256,'DEV descriptor commitments');
 need(await sha(generator)===hex(manifest.subarray(64,96))&&await sha(parameters)===hex(manifest.subarray(96,128)),'Source genesis commitments');
 await verifyManifest(devManifest,scene.contextId);
 need(await sha(context)===hex(devManifest.subarray(64,96))&&await sha(parameters)===hex(devManifest.subarray(96,128)),'Development manifest commitments');
 const codec=await openDevelopmentArchitecture(wasm,{context,contextId:scene.contextId});
 const terrain=await openTerrainPages(new URL('./terrain/',import.meta.url),scene.sourceWorld,scene.terrainCatalogSha256);
 const world=await openWorldRuntime(wasm,{worldId:scene.sourceWorld,manifest,generator,parameters});
 const loader=createChunkStream(world,{expectedHash:terrain.expectedHash,getTile:terrain.getTile,maxInflight:4});
 const materials=await openDevelopmentCityMaterials(new URL('./materials/city-materials.json',import.meta.url),{sourceWorld:scene.sourceWorld,sourceCitySha256:scene.citySha256,indexSha256:scene.materials.indexSha256,maxPages:8});
 const terrainReceipt=await readJSON('./materials/terrain-materials.json',100000,scene.materials.terrainReceiptSha256);
 need(terrainReceipt.scope==='terrain-v1'&&terrainReceipt.canonicalWorld===false&&terrainReceipt.contextId===scene.contextId&&terrainReceipt.sourceWorld===scene.sourceWorld&&terrainReceipt.sourceCitySha256===scene.citySha256&&Array.isArray(terrainReceipt.sourceHashes)&&!terrainReceipt.sourceHashes.length,'A06 terrain-only receipt');
 const baseAtlas={worldId:scene.contextId,canonicalWorld:false,scope:'terrain-v1',sourceHashes:[],terrainWorldId:scene.sourceWorld,provenanceSha256:scene.materials.terrainReceiptSha256,row:terrainReceipt.row,
  albedoSha256:terrainReceipt.albedoSha256,roughnessSha256:terrainReceipt.roughnessSha256,
  albedo:await readAsset('./materials/'+terrainReceipt.albedo,332928,terrainReceipt.albedoSha256),
  roughness:await readAsset('./materials/'+terrainReceipt.roughness,83232,terrainReceipt.roughnessSha256)};
 const plans=catalog.plans,index=catalog.chunkIndex;
 const binding=await readJSON('./materials/plan-bindings.json',1000000,scene.materials.bindingsSha256);
 need(binding.contextId===scene.contextId&&binding.sourceCitySha256===scene.citySha256&&binding.canonicalWorld===false&&Object.keys(binding.bindings).length===63,'Exact material plan binding');
 need(Object.keys(plans).length===63&&materials.profileIds().length===63&&Object.keys(index).length===24,'Actual complete city required');
 for(const [parcel,p] of Object.entries(plans)){
  const profile=materials.profile(parcel);
  need(p.parcel===parcel&&p.contextId===scene.contextId&&profile?.building===p.sourceBuilding&&profile.history===p.stateEvent&&profile.build_event===p.construction&&binding.bindings[p.sourceHash]?.parcel===parcel&&binding.bindings[p.sourceHash]?.albedoSha256===profile.albedo_sha256&&binding.bindings[p.sourceHash]?.roughnessSha256===profile.roughness_sha256,'A06/A05 exact lineage');
 }
 let closed=false;
 function closure(feet,previous){
  const [x,,z]=feet.map(Number);need([x,z].every(Number.isSafeInteger),'Actual physical feet');
  const keys=new Set();
  for(let cx=Math.floor((x-1200)/10000);cx<=Math.floor((x+1200)/10000);cx++)for(let cz=Math.floor((z-1200)/10000);cz<=Math.floor((z+1200)/10000);cz++)keys.add(ck(cx,cz));
  // Retain a retiring tile until 20m clearance. This avoids edge oscillation
  // without moving the player or reducing the required 12m admission margin.
  for(const k of previous?.keys??[]){const [cx,cz]=k.split(',').map(Number);if(x>=cx*10000-2000&&x<=(cx+1)*10000+2000&&z>=cz*10000-2000&&z<=(cz+1)*10000+2000)keys.add(k);}
  const parcels=new Set();
  for(;;){const n=keys.size,m=parcels.size;for(const k of keys)for(const p of index[k]??[])parcels.add(p);for(const p of parcels)for(const k of plans[p].chunks)keys.add(k);if(n===keys.size&&m===parcels.size)break;need(keys.size<=64&&parcels.size<=63,'Complete closure exceeds budget');}
  const out={keys:[...keys].sort(),parcels:[...parcels].sort()};
  return {...out,key:out.keys.join(';')+'|'+out.parcels.join(';')};
 }
 const origin=catalog.spawn.slice();
 async function build(feet,revision,previous){
  need(!closed,'City source closed');
  const c=closure(feet,previous),[x,,z]=feet.map(Number),cx=Math.floor(x/10000),cz=Math.floor(z/10000);
  const radius=Math.max(1,...c.keys.map(k=>{const [a,b]=k.split(',').map(Number);return Math.max(Math.abs(a-cx),Math.abs(b-cz));}));
  need(radius<=2,'Active closure exceeds bounded terrain radius');
  loader.update(BigInt(x),BigInt(z),radius,source.epoch,0);
  const status=await loader.settle();need(status.ready&&!status.failures,'Missing natural terrain coverage');
  const admitted=loader.tiles(),all=await terrain.projectAdmitted(admitted);
  const keys=new Set(c.keys),selected=admitted.filter(e=>keys.has(ck(e.request.cx,e.request.cz)));
  need(selected.length===keys.size,'Incomplete exact collision terrain');
  const near=await terrain.projectAdmitted(selected);
  const renderRecords=all.renderRecords.map((record,i)=>({...record,near:keys.has(ck(...all.physicsTiles[i].chunk)),renderLod:0}));
  const physicalPlans=[],records=[],colliderRecords=[],expectedMeshes=[],materialPages=[];
  for(const parcel of c.parcels){
   const p=plans[parcel],base='./city-buildings/'+parcel+'/';
   const raw=await readAsset(base+'plan.dev',p.planLength,p.planSha256);need(raw.length===p.planLength,'Plan byte length');
   codec.verifyPlan(p.sourceHash,raw);
   const pack=await readAsset(base+'colliders.pack',p.colliderLength,p.colliderSha256);need(pack.length===p.colliderLength,'Collider pack length');
   const cols=[];
   for(const v of p.colliders){
    const b=pack.slice(v.offset,v.offset+v.length);need(b.length===v.length,'Collider slice');// A07 independently decodes and hashes every collider in the admitted raw packet.
    
    cols.push({hash:v.hash,bytes:b});
   }
   physicalPlans.push({hash:p.sourceHash,bytes:raw,colliders:cols});
   const page=await materials.acquireForDevelopmentBuilding({sourceCitySha256:scene.citySha256,parcel,building:p.sourceBuilding,history:p.stateEvent});
   try{
    materialPages.push({worldId:scene.contextId,canonicalWorld:false,sourceHashes:[p.sourceHash],row:2,albedoSha256:page.profile.albedo_sha256,roughnessSha256:page.profile.roughness_sha256,albedo:page.albedo.slice(),roughness:page.roughness.slice()});
   }finally{page.release();}
   for(const m of p.meshes){
    const b=await readAsset(base+m.file,m.length,m.rawSha256);need(b.length===m.length,'Mesh byte length');codec.verifyMesh(m.hash,raw,b);
    records.push({kind:6,schema:2,sourceHash:p.sourceHash,meshHash:m.hash,part:m.part,bytes:b,source:{kind:4,schema:2,bytes:raw},near:true});
    expectedMeshes.push({...m,sourceHash:p.sourceHash,materialPage:materialPages.length});
   }
  }
  need(materialPages.length<=31&&renderRecords.length+records.length<=96,'Complete scene budget exceeded (no silent omission)');
  const identity={domain:'DEV-CITY-v1',canonicalWorld:false,contextId:scene.contextId,terrainWorldId:scene.sourceWorld,planHashes:physicalPlans.map(p=>p.hash).sort()};
  const tileHashes=t=>Object.fromEntries(t.map(v=>[ck(...v.chunk),v.sourceHash]));
  const nearCatalog={...identity,tileHashes:tileHashes(near.physicsTiles)},fullCatalog={...identity,tileHashes:tileHashes(all.physicsTiles)};
  const physics={revision,origin,spawn:catalog.spawn,plans:physicalPlans,tiles:selected.map(e=>({chunk:[Number(e.request.cx),Number(e.request.cz)],hash:e.hash,bytes:e.bytes}))};
  const render={worldId:scene.contextId,manifest,development:{contextId:scene.contextId,sourceWorldId:scene.sourceWorld,context,wasm},records:[...records,...renderRecords],atlas:baseAtlas,materialPages,roadSurface:{contextId:scene.contextId,sourceWorldId:scene.sourceWorld,sha256:scene.roadSha256,bytes:roadSurface}};
  return {...c,revision,render,physics,nearCatalog,fullCatalog,expectedMeshes,nearTiles:near.physicsTiles};
 }
 async function verifyAudit(a,w){
  need(a?.backend==='WebGL2'&&a.domain==='DEV-CITY-v1'&&a.canonicalWorld===false&&a.contextId===scene.contextId&&a.terrainWorldId===scene.sourceWorld,'Actual DEV GPU readback required');
  need(same(normalized(a.sourceCatalog),normalized(w.fullCatalog))&&same(normalized(a.nearSourceCatalog),normalized(w.nearCatalog)),'Exact full/near source mismatch');
  const by=new Map(w.expectedMeshes.map(m=>[m.hash,m]));
  for(const b of a.batches.filter(b=>b.kind===4)){
   const m=by.get(b.meshHash);need(m&&b.sourceHash===m.sourceHash&&b.sha256===m.gpuSha256&&b.count===m.count&&b.part===m.part&&same(b.chunk,m.chunk.split(','))&&same(b.origin,m.origin)&&same(Object.entries(b.materials).sort(),Object.entries(m.materials).sort())&&b.materialPage===m.materialPage,'Actual independent A05 GPU range mismatch');
   by.delete(b.meshHash);
  }
  need(by.size===0&&a.meshBytes===a.batches.reduce((n,b)=>n+b.count*28,0),'Incomplete GPU ranges');
  need(a.albedoSha256===baseAtlas.albedoSha256&&a.roughnessSha256===baseAtlas.roughnessSha256&&a.materialPages.length===w.render.materialPages.length,'A06 terrain/page readback');
  for(const [i,p] of w.render.materialPages.entries()){const v=a.materialPages[i];need(v.albedoSha256===p.albedoSha256&&v.roughnessSha256===p.roughnessSha256,'A06 exact plan page readback');}
  const t=new Map(w.nearTiles.map(v=>[v.sourceHash,v]));
  for(const b of a.nearBatches.filter(b=>b.kind===10)){const v=t.get(b.sourceHash);need(v&&b.count===600&&same(b.origin,v.origin.map(String))&&b.materials[String(v.material)]===600,'Natural LOD0 GPU range');t.delete(b.sourceHash);}
  need(!t.size,'Missing near terrain readback');
  // Explicit field-name mapping of the *actual* audited near catalogue. The
  // source terrain identity is never replaced with the development context.
  const c=a.nearSourceCatalog;
  return {canonicalWorld:false,contextId:c.contextId,sourceWorld:c.terrainWorldId,planHashes:c.planHashes.slice(),tileHashes:{...c.tileHashes}};
 }
 function roomAt(feet,parcels=Object.keys(plans)){
  const hits=[];for(const parcel of parcels){const p=plans[parcel];for(const r of p.rooms)if(matches(feet,r,p.origin))hits.push({planHash:p.sourceHash,room:r.id,parcel});}
  return hits.length===1?hits[0]:null;
 }
 return {catalog,manifest,context,devManifest,generator,parameters,origin,build,verifyAudit,roomAt,windowKey:(feet,previous)=>closure(feet,previous).key,
  stats:()=>({terrain:terrain.stats(),stream:loader.snapshot(),materials:materials.stats()}),close(){closed=true;loader.dispose();world.close();codec.close();}};
}
