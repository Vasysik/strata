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
 const [catalog,manifest,context,devManifest,generator,parameters,grammar,wasm,roadSurface,transport,acoustics]=await Promise.all([
  readJSON('./city-catalog.json',8*1024*1024,scene.catalogSha256),
  readAsset('./manifest.bin',160,scene.sourceManifestSha256),
  readAsset('./context.bin',232,scene.descriptorSha256),
  readAsset('./dev-manifest.bin',160,scene.devManifestSha256),
  readAsset('./generator.txt',2*1024*1024),readAsset('./params.txt',2*1024*1024),
  readAsset('./grammar.txt',2*1024*1024,scene.grammarSha256),
  readAsset('./terrain/strata_web.wasm',16*1024*1024,scene.codecWasmSha256),
  scene.transport?null:readAsset('./road-surface.json',2*1024*1024,scene.roadSha256),
  scene.transport?readJSON('./transport/index.json',2*1024*1024,scene.transport.indexSha256):null,
  scene.materials.acousticsSha256?readJSON('./materials/city-acoustics.json',4*1024*1024,scene.materials.acousticsSha256):null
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
 const {openArchitectureAssets}=scene.horizon?await import('./architecture-assets.mjs'):{openArchitectureAssets:null};
 const nearAssets=openArchitectureAssets?.({contextId:scene.contextId,plans,codec,readAsset,maxBytes:16*1024*1024,maxPlans:12});
 const farAssets=openArchitectureAssets?.({contextId:scene.contextId,plans,codec,readAsset,maxBytes:4*1024*1024,maxPlans:8});
 const farTerrain=scene.horizon?await openTerrainPages(new URL('./terrain/',import.meta.url),scene.sourceWorld,scene.terrainCatalogSha256):null;
 if(transport)need(transport.canonicalWorld===false&&transport.contextId===scene.contextId&&transport.sourceWorld===scene.sourceWorld&&transport.citySha256===scene.citySha256&&transport.counts['road-union']===7164&&transport.physicalTransportAccepted===false,'Exact transport package');
 if(acoustics)need(acoustics.canonicalWorld===false&&acoustics.contextId===scene.contextId&&acoustics.sourceCitySha256===scene.citySha256&&Object.keys(acoustics.plans).length===63&&acoustics.materials.length===6,'Exact A06 acoustics');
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
  return {...out,key:out.keys.join(';')+'|'+out.parcels.join(';')+(transport?'|'+ck(Math.floor(x/10000),Math.floor(z/10000)):'')};
 }
 const origin=catalog.spawn.slice();
 const terrainIndex=scene.horizon?await readJSON('./terrain/catalog.json',2*1024*1024,scene.terrainCatalogSha256):null;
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
  const physicalPlans=[],records=[],expectedMeshes=[],materialPages=[],transportPages=[],expectedTransport=[];
  let inputBytes=renderRecords.reduce((n,r)=>n+r.bytes.length,0),gpuBytes=renderRecords.length*600*28,rangeCount=renderRecords.length;
  if(transport){
   const {projectTransportPage}=await import('./render/transport-projection.mjs');
   const tileMap=new Map(admitted.map(e=>[e.hash,e.bytes]));
   for(const e of admitted){const k=ck(e.request.cx,e.request.cz),p=transport.pages[k];if(!p)continue;
    need(p.terrainHash===e.hash&&p.bytes<=2000000,'Transport tile binding');
    const raw=await readAsset('./transport/'+p.path,p.bytes,p.sha256);
    const projected=projectTransportPage(raw,tileMap,{contextId:scene.contextId,sourceWorld:scene.sourceWorld,citySha256:scene.citySha256});
    need(projected.data.length===p.triangles*21&&same(Object.entries(projected.counts).sort(),Object.entries(p.parts).sort()),'Transport count');
    expectedTransport.push({hash:p.sha256,terrainHash:e.hash,count:p.triangles*3,sha256:await sha(new Uint8Array(projected.data.buffer)),materials:projected.materials,origin:projected.origin.map(String),parts:projected.counts});
    transportPages.push({contextId:scene.contextId,sourceWorldId:scene.sourceWorld,citySha256:scene.citySha256,sha256:p.sha256,bytes:raw});
    inputBytes+=raw.length;gpuBytes+=projected.data.byteLength;rangeCount++;
   }
  }else if(roadSurface){inputBytes+=roadSurface.length;}
  const nearSet=new Set(c.parcels),visible=[...c.parcels];
  function cost(p,near){const meshes=p.meshes.filter(m=>near||m.part==='exterior');return {ranges:meshes.length,input:meshes.reduce((n,m)=>n+m.length+p.planLength,0),gpu:meshes.reduce((n,m)=>n+m.count*28,0)};}
  for(const parcel of c.parcels){const d=cost(plans[parcel],true);inputBytes+=d.input;gpuBytes+=d.gpu;rangeCount+=d.ranges;}
  need(!transport||(inputBytes<=12000000&&gpuBytes<=12000000&&rangeCount<=96&&visible.length<=31),'Complete near set exceeds A02 bounds');
  if(transport&&!scene.horizon){const far=[...new Set(admitted.flatMap(e=>index[ck(e.request.cx,e.request.cz)]??[]))].filter(p=>!nearSet.has(p));
   far.sort((a,b)=>Math.hypot(plans[a].origin[0]-x,plans[a].origin[2]-z)-Math.hypot(plans[b].origin[0]-x,plans[b].origin[2]-z)||a.localeCompare(b));
   for(const parcel of far){const d=cost(plans[parcel],false);if(visible.length>=31||inputBytes+d.input>12000000||gpuBytes+d.gpu>12000000||rangeCount+d.ranges>96)continue;visible.push(parcel);inputBytes+=d.input;gpuBytes+=d.gpu;rangeCount+=d.ranges;}
  }
  for(const parcel of visible){
   const isNear=nearSet.has(parcel);
   const p=plans[parcel],base='./city-buildings/'+parcel+'/';
   const asset=nearAssets?await nearAssets.load(parcel,isNear?'complete':'exterior'):null;
   const raw=asset?.plan??await readAsset(base+'plan.dev',p.planLength,p.planSha256);need(raw.length===p.planLength,'Plan byte length');
   codec.verifyPlan(p.sourceHash,raw);
   if(isNear){let cols=asset?.colliders;
    if(!cols){const pack=await readAsset(base+'colliders.pack',p.colliderLength,p.colliderSha256);need(pack.length===p.colliderLength,'Collider pack length');cols=p.colliders.map(v=>({hash:v.hash,bytes:pack.slice(v.offset,v.offset+v.length)}));}
    need(cols.length===p.colliders.length,'Complete colliders');
    physicalPlans.push({hash:p.sourceHash,bytes:raw,colliders:cols});}
   const page=await materials.acquireForDevelopmentBuilding({sourceCitySha256:scene.citySha256,parcel,building:p.sourceBuilding,history:p.stateEvent});
   try{
    materialPages.push({worldId:scene.contextId,canonicalWorld:false,sourceHashes:[p.sourceHash],row:2,albedoSha256:page.profile.albedo_sha256,roughnessSha256:page.profile.roughness_sha256,albedo:page.albedo.slice(),roughness:page.roughness.slice()});
   }finally{page.release();}
   for(const m of p.meshes){if(!isNear&&m.part!=='exterior')continue;
    const b=asset?.meshes.find(v=>v.hash===m.hash)?.bytes??await readAsset(base+m.file,m.length,m.rawSha256);need(b.length===m.length,'Mesh byte length');codec.verifyMesh(m.hash,raw,b);
    records.push({kind:6,schema:2,sourceHash:p.sourceHash,meshHash:m.hash,part:m.part,bytes:b,source:{kind:4,schema:2,bytes:raw},near:isNear});
    expectedMeshes.push({...m,sourceHash:p.sourceHash,materialPage:materialPages.length});
   }
  }
  need(materialPages.length<=31&&renderRecords.length+records.length<=96,'Complete scene budget exceeded (no silent omission)');
  const identity={domain:'DEV-CITY-v1',canonicalWorld:false,contextId:scene.contextId,terrainWorldId:scene.sourceWorld,planHashes:physicalPlans.map(p=>p.hash).sort()};
  const tileHashes=t=>Object.fromEntries(t.map(v=>[ck(...v.chunk),v.sourceHash]));
  const nearCatalog={...identity,tileHashes:tileHashes(near.physicsTiles)},fullCatalog={...identity,planHashes:visible.map(p=>plans[p].sourceHash).sort(),tileHashes:tileHashes(all.physicsTiles)};
  const physics={revision,origin,spawn:catalog.spawn,plans:physicalPlans,tiles:selected.map(e=>({chunk:[Number(e.request.cx),Number(e.request.cz)],hash:e.hash,bytes:e.bytes}))};
  const render={worldId:scene.contextId,manifest,development:{contextId:scene.contextId,sourceWorldId:scene.sourceWorld,context,wasm},records:[...records,...renderRecords],atlas:baseAtlas,materialPages,...(transport?{transportPages}:{roadSurface:{contextId:scene.contextId,sourceWorldId:scene.sourceWorld,sha256:scene.roadSha256,bytes:roadSurface}})};
  return {...c,revision,render,physics,nearCatalog,fullCatalog,expectedMeshes,expectedTransport,nearTiles:near.physicsTiles,visible};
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
  if(transport){const pending=new Map(w.expectedTransport.map(t=>[t.hash,t]));for(const b of a.batches.filter(b=>b.kind==='road')){const t=pending.get(b.sourceHash);need(t&&b.domain==='A03-transport-render-v1'&&b.terrainHash===t.terrainHash&&b.count===t.count&&b.sha256===t.sha256&&same(b.origin,t.origin)&&same(Object.entries(b.materials).sort(),Object.entries(t.materials).sort()),'Actual transport GPU bytes');pending.delete(b.sourceHash);}need(!pending.size,'Incomplete transport GPU readback');}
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
 // A02 independent residency, source-owned exterior-only partition.
 const horizonProvider=scene.horizon?{
  candidates(eye){
   const [x,,z]=eye,cx=Math.floor(x/10000),cz=Math.floor(z/10000),choices=[];
   const [minX,minZ,maxX,maxZ]=terrainIndex.bounds;
   for(let a=Math.max(minX,cx-7);a<Math.min(maxX,cx+8);a++)for(let b=Math.max(minZ,cz-7);b<Math.min(maxZ,cz+8);b++){
    const dist=Math.hypot((a+.5)*10000-x,(b+.5)*10000-z);if(dist>80000)continue;
    const t=transport?.pages[ck(a,b)];choices.push({key:'tile:'+ck(a,b),kind:'tile',x:a,z:b,distance:dist,bytes:16800+(t?.triangles??0)*84});
   }
   for(const [parcel,p] of Object.entries(plans)){
    const dist=Math.hypot(p.origin[0]-x,p.origin[2]-z);if(dist>80000)continue;
    choices.push({key:'plan:'+parcel,kind:'plan',parcel,distance:dist,bytes:416160+p.meshes.filter(m=>m.part==='exterior').reduce((n,m)=>n+m.count*28,0)});
   }
   choices.sort((a,b)=>a.distance-b.distance||a.key.localeCompare(b.key));
   const wanted=[];let total=416160;
   for(const c of choices){if(wanted.length>=240||total+c.bytes>39000000)continue;wanted.push(c);total+=c.bytes;}
   return wanted;
  },
  async load(candidate,signal){
   signal.throwIfAborted();need(!closed,'City source closed');
   const spec={worldId:scene.contextId,manifest,development:{contextId:scene.contextId,sourceWorldId:scene.sourceWorld,context,wasm},records:[],atlas:baseAtlas};
   if(candidate.kind==='tile'){
    const request={cx:BigInt(candidate.x),cz:BigInt(candidate.z),epoch:source.epoch,layer:0};
    const hash=farTerrain.expectedHash(request),bytes=await farTerrain.getTile(request,{signal});world.verifyTile(request,hash,bytes);
    const p=await farTerrain.projectAdmitted([{request,hash,bytes}]);
    spec.records=[{...p.renderRecords[0],near:false,renderLod:1}];
    const t=transport?.pages[ck(candidate.x,candidate.z)];if(t){
     need(t.terrainHash===hash,'Far transport tile');const raw=await readAsset('./transport/'+t.path,t.bytes,t.sha256);
     spec.transportPages=[{contextId:scene.contextId,sourceWorldId:scene.sourceWorld,citySha256:scene.citySha256,sha256:t.sha256,bytes:raw}];
    }
    signal.throwIfAborted();return {spec,expected:[]};
   }
   const parcel=candidate.parcel,p=plans[parcel],asset=await farAssets.load(parcel,'exterior');signal.throwIfAborted();
   const page=await materials.acquireForDevelopmentBuilding({sourceCitySha256:scene.citySha256,parcel,building:p.sourceBuilding,history:p.stateEvent});
   try{spec.materialPages=[{worldId:scene.contextId,canonicalWorld:false,sourceHashes:[p.sourceHash],row:2,albedoSha256:page.profile.albedo_sha256,roughnessSha256:page.profile.roughness_sha256,albedo:page.albedo.slice(),roughness:page.roughness.slice()}];}
   finally{page.release();}
   spec.records=asset.meshes.map(m=>({kind:6,schema:2,sourceHash:p.sourceHash,meshHash:m.hash,part:m.part,bytes:m.bytes,source:{kind:4,schema:2,bytes:asset.plan},near:false}));
   signal.throwIfAborted();return {spec,expected:p.meshes.filter(m=>m.part==='exterior').map(m=>({...m,sourceHash:p.sourceHash}))};
  }
 }:null;
 const acoustic=acoustics?(await import('./materials/city-acoustics.mjs')).createCityAcoustics(acoustics,scene,plans):null;
 return {catalog,manifest,context,devManifest,generator,parameters,origin,build,verifyAudit,roomAt,acoustic,transport,horizonProvider,windowKey:(feet,previous)=>closure(feet,previous).key,
  stats:()=>({terrain:terrain.stats(),stream:loader.snapshot(),materials:materials.stats(),architecture:nearAssets?.stats()??null,farArchitecture:farAssets?.stats()??null,farTerrain:farTerrain?.stats()??null}),close(){closed=true;nearAssets?.close();farAssets?.close();loader.dispose();world.close();codec.close();}};
}
