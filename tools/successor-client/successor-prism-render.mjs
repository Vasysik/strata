// Bounded successor-only A02 render admission for a local two-parcel DEV pilot.
export const PILOT_WORLD='c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f';
export const PILOT_CONTEXT='93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0';
export const PILOT_TERRAIN_BODY='67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c';
const SOURCE_ARCHIVE='1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17';
const NATURE_TILE='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
export const PILOT_PARCELS=Object.freeze({
 'c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9':'439e2d8af94efede1c7887132dfabdaea9949081a260382e22e11a23724afd7b',
 '2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb':'cb1086091b364c2631a408b972b55ca63393361e00f16eadab729d26f583231e'
});
const RENDER_DOMAIN='DEV-PRISM-v1';
const MATERIAL_ID=Object.freeze({'concrete-plinth':1,'weathered-panel':2,'flat-dark-roof':3,'roof-fascia':3,'workshop-roof-monitor':4,'poured-concrete':1,'pale-weathered-concrete':2,'aged-dark-roof':3,'stained-concrete':5});
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const require=(v,m)=>{if(!v)throw Error(m);};
const id=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const b64=x=>Uint8Array.from(atob(x),c=>c.charCodeAt(0));
const safe=Number.isSafeInteger;
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const bytes=x=>new Uint8Array(x.buffer,x.byteOffset,x.byteLength);
const SHA=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join('');

export async function decodePilotScene({terrainBody,parcels}){
 require(terrainBody instanceof Uint8Array&&terrainBody.length<=100000,'Pilot terrain package bound');
 const terrain=terrainBody.slice();
 require(await SHA(terrain)===PILOT_TERRAIN_BODY,'Pilot terrain body differs from verified bytes');
 const carrier=parse(terrain);
 require(carrier.schema==='STRATA_A00_DEV_TERRAIN_C1_CARRIER_V1'&&carrier.official_world===false&&
  carrier.full_A07_scene_accepted===false&&carrier.engineered_surfaces_present===false&&carrier.source_ZIP_sha256===SOURCE_ARCHIVE&&
  carrier.experimental_source_world_id===PILOT_WORLD&&same(carrier.rect_chunk,[-11,4,-8,5])&&carrier.chunks.length===8,
  'Pilot terrain provenance');
 const manifest=b64(carrier.manifest_b64);
 require(manifest.length===160,'Pilot terrain manifest length');
 const tileHashes={},entries=[];
 for(const entry of carrier.chunks){
  const k=entry.chunk.join(','),[cx,cz]=entry.chunk;
  const raw=b64(entry.record_b64);
  require([cx,cz].every(safe)&&cx>=-11&&cx<=-8&&cz>=4&&cz<=5&&raw.length===1057&&
   !(k in tileHashes)&&entry.source_A03_tile_sha256===NATURE_TILE&&id(entry.c1_record_hash)&&id(entry.raw_sha256)&&
   await SHA(raw)===entry.raw_sha256,'Pilot original C1 tile mismatch');
  const view=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
  require(view.getBigInt64(34,true)===BigInt(cx)&&view.getBigInt64(42,true)===BigInt(cz)&&
   view.getUint32(50,true)===carrier.latest_static_epoch&&view.getUint8(54)===0,'Pilot terrain coordinate/epoch mismatch');
  tileHashes[k]=entry.c1_record_hash;
  entries.push({kind:10,schema:1,sourceHash:entry.c1_record_hash,bytes:raw,near:true,renderLod:0});
 }
 require(Array.isArray(parcels)&&parcels.length===2,'Exact two pilot parcel bodies required');
 const rawHashes=[],bodies=[],buildings=[];
 for(const entry of [...parcels].sort((a,b)=>a.parcel.localeCompare(b.parcel))){
  const p=entry.parcel,raw=entry.rawBytes;
  require(Object.hasOwn(PILOT_PARCELS,p)&&raw instanceof Uint8Array&&raw.length<=256*1024,
   'Unexpected pilot parcel bytes');
  const payload=raw.slice(),digest=await SHA(payload);
  require(digest===PILOT_PARCELS[p]&&!rawHashes.includes(digest),'Pilot parcel body hash mismatch');
  const model=parse(payload),d=model.decision;
  require(model.parcel_id===p&&d.parcel_id===p&&d.source_nature_sha256===NATURE_TILE&&
   d.engineered_foundation_accepted===false&&d.access.foot_access_accepted===false&&
   model.a05_admission===null&&model.a07_admission===null&&model.draw_double_sided===true&&
   id(d.assignment_id)&&id(d.decision_id),'Pilot parcel source lineage');
  rawHashes.push(digest);bodies.push(payload);buildings.push({parcel:p,sourceHash:digest,model});
 }
 return {manifest,entries,tileHashes,rawHashes,bodies,buildings};
}

export async function projectSuccessorPrism(w,spec,projectTerrain){
 const {manifest,entries,tileHashes,rawHashes,buildings}=await decodePilotScene(spec.successorPrism);
 const base=await materialPage(PILOT_TERRAIN_BODY);
 const terrainAtlas={...base,worldId:PILOT_WORLD,terrainWorldId:PILOT_WORLD,scope:'terrain-v1',
  sourceHashes:[],provenanceSha256:PILOT_TERRAIN_BODY};
 // Original A02 Rust/WASM verifies and projects type-10 source records, not an emulated terrain mesh.
 const ground=await projectTerrain(w,{worldId:PILOT_WORLD,manifest,records:entries,atlas:terrainAtlas});
 require(ground.chunks.length===8&&ground.chunks.every(c=>c.kind===10&&c.count===600),'Pilot natural WASM projection');
 const pieces=[ground.verts],ranges=ground.chunks.slice(),pages=[];
 let size=ground.verts.length;
 for(const {parcel,sourceHash,model} of buildings){
  const {data,origin,min,max}=exterior(model);
  const a=await materialPage(sourceHash);pages.push(a);
  ranges.push({slot:ranges.length,first:size/7,count:data.length/7,origin,min,max,kind:'successor-exterior',
   sourceHash,parcel,near:true,materialPage:pages.length,domain:RENDER_DOMAIN});
  pieces.push(data);size+=data.length;
 }
 require(size*4<=2*1024*1024,'Pilot render buffer budget');
 const verts=new Float32Array(size);let off=0;
 for(const p of pieces){verts.set(p,off);off+=p.length;}
 return {manifest:{...ground.manifest,worldId:PILOT_CONTEXT,contextId:PILOT_CONTEXT,
  terrainWorldId:PILOT_WORLD,domain:RENDER_DOMAIN,canonicalWorld:false},
  verts,chunks:ranges,atlas:{...ground.atlas,pages},sourceHashes:[...Object.values(tileHashes),...rawHashes]};
}

export function exterior(m){
 const points=m.positions_xzy_cm,faces=m.triangles_with_material;
 require(points.length>=3&&points.length<=10000&&faces.length>0&&faces.length<=4096,'Pilot exterior geometry bound');
 require(points.every(p=>Array.isArray(p)&&p.length===3&&p.every(safe)&&p[0]>=-110000&&p[0]<-70000&&
  p[1]>=40000&&p[1]<60000&&Math.abs(p[2])<1000000),'Exterior vertex outside exact terrain carrier');
 const ox=Math.floor(Math.min(...points.map(p=>p[0]))/10000)*10000;
 const oz=Math.floor(Math.min(...points.map(p=>p[1]))/10000)*10000;
 const p=points.map(([x,z,y])=>[(x-ox)*.01,y*.01,(z-oz)*.01]);
 const data=new Float32Array(faces.length*21);
 const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 let off=0;
 for(const [ia,ib,ic,tag] of faces){
  const a=p[ia],b=p[ib],c=p[ic];
  require(a&&b&&c&&Object.hasOwn(MATERIAL_ID,tag),'Invalid native index/material mapping');
  const u=b.map((v,i)=>v-a[i]),v=c.map((v,i)=>v-a[i]);
  let n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
  const len=Math.hypot(...n);require(len>1e-8,'Degenerate raw exterior triangle');
  n=n.map(w=>w/len);
  for(const point of [a,b,c]){
   for(let j=0;j<3;j++){min[j]=Math.min(min[j],point[j]);max[j]=Math.max(max[j],point[j]);}
   data.set([...point,...n,MATERIAL_ID[tag]],off);off+=7;
  }
 }
 return {data,origin:[BigInt(ox),0n,BigInt(oz)],min,max};
}

// Local DEV material recipe, compatible with the renderer's A06 atlas ABI.
// Source-bound and deterministic; this is not an A06 producer approval.
export async function materialPage(seed){
 const rgba=new Uint8Array(408*204*4),rough=new Uint8Array(408*204);
 const salt=Number.parseInt(seed.slice(0,8),16)|0,gray=[132,151,82,110,101,142];
 const rand=(x,y,j)=>{let n=Math.imul(x^salt,0x9e3779b1)^Math.imul(y+101,0x85ebca6b)^Math.imul(j+13,0xc2b2ae35);n^=n>>>13;n=Math.imul(n,0x85ebca6b);return (n^(n>>>16))>>>0;};
 for(let y=0;y<204;y++)for(let x=0;x<408;x++){
  const j=Math.floor(x/68),row=Math.floor(y/68),u=Math.max(0,Math.min(63,x%68-2)),v=Math.max(0,Math.min(63,y%68-2));
  const streak=(rand(u,0,j)&7)<2?Math.floor(v/6):0;
  const seam=(j===1&&(u===0||u===63||v===0||v===63))?18:0;
  const value=gray[j]+(rand(u,v,j)%17)-8-streak-seam-row*3;
  const i=y*408+x,o=i*4;
  rgba[o]=value;rgba[o+1]=value+(j===0?-1:0);rgba[o+2]=value+(j===4?2:-2);rgba[o+3]=255;
  rough[i]=[214,194,228,203,219,168][j]+(rand(v,u,j)&7);
 }
 return {albedo:rgba,roughness:rough,row:2,albedoSha256:await SHA(rgba),roughnessSha256:await SHA(rough)};
}

export async function expectedPilotGpu(projection){
 const batches=[];
 for(const c of projection.chunks){
  const part=projection.verts.subarray(c.first*7,(c.first+c.count)*7),materials={};
  for(let i=6;i<part.length;i+=7)materials[part[i]]=(materials[part[i]]??0)+1;
  batches.push({kind:c.kind,sourceHash:c.sourceHash,origin:c.origin.map(String),count:c.count,sha256:await SHA(bytes(part)),
   materials,...(c.kind==='successor-exterior'?{domain:c.domain,parcel:c.parcel,materialPage:c.materialPage}:{})});
 }
 const a=projection.atlas;
 return {batches,materialPages:a.pages.map((v,i)=>({page:i+1,albedoSha256:v.albedoSha256,roughnessSha256:v.roughnessSha256})),
  albedoSha256:a.albedoSha256,roughnessSha256:a.roughnessSha256,meshBytes:projection.verts.byteLength};
}

export function verifyPilotGpuAudit(a,expected,expectedCatalog){
 require(a?.backend==='WebGL2'&&a.domain===RENDER_DOMAIN&&a.canonicalWorld===false&&
  a.contextId===PILOT_CONTEXT&&a.terrainWorldId===PILOT_WORLD,'No genuine successor WebGL2 audit');
 for(const k of Object.keys(expected))require(same(a[k],expected[k]),'Successor GPU range/material mismatch: '+k);
 require(same(a.sourceCatalog,expectedCatalog)&&same(a.nearSourceCatalog,expectedCatalog),
  'Successor GPU and physical source inventories differ');
}
export function pilotCatalog({tileHashes,rawHashes}){
 return {domain:RENDER_DOMAIN,canonicalWorld:false,contextId:PILOT_CONTEXT,terrainWorldId:PILOT_WORLD,
  planHashes:[],tileHashes,rawHashes:[...rawHashes].sort()};
}
