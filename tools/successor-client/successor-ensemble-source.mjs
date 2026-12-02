// AGC3 receives original bytes exclusively; do not normalize a civic wrapper into a building.
import {PILOT_CONTEXT,PILOT_WORLD,PILOT_TERRAIN_BODY} from './render/successor-prism-render.mjs';
import {exactRead,sha,CLUSTER_CONTENT,CLUSTER_INDEX} from './successor-agc2-source.mjs';
export const ENSEMBLE_CONTENT='76734aac37c87b6f3a56d96c907fbb581a3850a9e26055889c32750d5e2638c6';
export const ENSEMBLE_INDEX='188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3';
export const ENSEMBLE_RECEIPT='78720d73571b06d2bb21b2455150daae8f7bc8f2be14efd246cba3248e35763d';
const NATURE_TILE='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
const INPUT_ZIP='1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17';
const LOT_TSV='941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63';
const TERRAIN_CONTENT='b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896';
const id=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
const int=Number.isSafeInteger;
const fromHex=s=>Uint8Array.from(s.match(/../g),x=>parseInt(x,16));
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const b64=x=>Uint8Array.from(atob(x),c=>c.charCodeAt(0));
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const need=(v,m)=>{if(!v)throw Error(m);};
const RANGE_BUDGET=4*1024*1024;
const PARCEL_BUDGET=512*1024;
const CIVIC='civic_access_draft_v1', BUILDING='building_draft_v1';
const purpose=p=>['housing','workshop','public'].includes(p);
const box=b=>Array.isArray(b)&&b.length===4&&b.every(int)&&b[0]<b[2]&&b[1]<b[3];

async function exact(b,cap,pin){return b instanceof Uint8Array&&b.length>0&&b.length<=cap&&id(pin)&&await sha(b)===pin;}
export async function decodeEnsembleRoot({terrainBody,indexBody,receiptBody},pins){
 need(pins?.schema==='strata-a10-agc3-ensemble-local-v1'&&pins.terrainSha256===PILOT_TERRAIN_BODY&&
  pins.indexSha256===ENSEMBLE_INDEX&&pins.receiptSha256===ENSEMBLE_RECEIPT,
  'AGC3 independent source commitments absent');
 const ok=await Promise.all([exact(terrainBody,100000,PILOT_TERRAIN_BODY),exact(indexBody,64000,pins.indexSha256),exact(receiptBody,64000,pins.receiptSha256)]);
 need(ok.every(Boolean),'AGC3 source bytes differ from independent pins');
 const terrain=parse(terrainBody),index=parse(indexBody),receipt=parse(receiptBody);
 need(index.schema==='STRATA_A07_AGC2_ENSEMBLE_SOURCE_V1'&&index.ensemble_content_sha256===ENSEMBLE_CONTENT&&
  index.baseline_cluster_content_sha256===CLUSTER_CONTENT&&index.baseline_source_index_sha256===CLUSTER_INDEX&&
  index.assignment_sha256===LOT_TSV&&index.input_zip_sha256===INPUT_ZIP&&index.planning_context===PILOT_CONTEXT&&
  index.source_tile_sha256===NATURE_TILE&&index.terrain_carrier_content_sha256===TERRAIN_CONTENT&&index.terrain_source_world_id===PILOT_WORLD,
  'AGC3 index lineage is not the certified ensemble');
 need(receipt.schema==='STRATA_A07_AGC2_ENSEMBLE_SOURCE_RECEIPT_V1'&&receipt.index_sha256===pins.indexSha256&&
  receipt.ensemble_content_sha256===ENSEMBLE_CONTENT&&receipt.terrain_source_world_id===PILOT_WORLD&&
  receipt.terrain_carrier_content_sha256===TERRAIN_CONTENT&&receipt.source_nature_tile_sha256===NATURE_TILE&&
  receipt.coverage_is_complete_for_exact_generated_solids===true&&Object.keys(receipt.outside_current_terrain_by_parcel).length===0,
  'AGC3 wrong exact visual or terrain receipt');
 need(terrain.experimental_source_world_id===PILOT_WORLD&&terrain.content_sha256===TERRAIN_CONTENT&&terrain.official_world===false&&
  terrain.engineered_surfaces_present===false&&terrain.chunks.length===8,'AGC3 terrain provenance');
 const manifest=b64(terrain.manifest_b64);need(manifest.length===160,'AGC3 manifest byte count');
 const tiles=new Map(),lots=new Map(),receiptTiles=new Map(receipt.closed_terrain_certificates.map(t=>[t.chunk.join(','),t.c1_record_hash]));
 for(const t of terrain.chunks){
  const [x,z]=t.chunk,raw=b64(t.record_b64),key=x+','+z;
  need(int(x)&&x>=-11&&x<=-8&&[4,5].includes(z)&&!tiles.has(key)&&t.source_A03_tile_sha256===NATURE_TILE&&
   raw.length===1057&&await sha(raw)===t.raw_sha256&&id(t.c1_record_hash)&&receiptTiles.get(key)===t.c1_record_hash,
   'AGC3 original C1 tile mismatch');
  const v=new DataView(raw.buffer);need(v.getBigInt64(34,true)===BigInt(x)&&v.getBigInt64(42,true)===BigInt(z),'AGC3 terrain coordinate mismatch');
  tiles.set(key,{key,x,z,kind:10,schema:1,sourceHash:t.c1_record_hash,bytes:raw,near:true,renderLod:0});
 }
 for(const p of index.parcels){
  const visual=receipt.visual_source_per_parcel[p.parcel_id];
  need(id(p.parcel_id)&&id(p.raw_sha256)&&!lots.has(p.parcel_id)&&purpose(p.purpose)&&p.source_nature_tile_sha256===NATURE_TILE&&
   int(p.solid_count)&&p.solid_count>0&&box(p.bounds_xz_numerator_cm)&&Array.isArray(p.required_closed_terrain_chunks)&&
   p.required_closed_terrain_chunks.length>0&&p.required_closed_terrain_chunks.every(t=>tiles.has(t.join(',')))&&
   visual?.raw_sha256===p.raw_sha256&&visual.purpose===p.purpose&&visual.typed_record===p.record_kind&&int(visual.source_epoch)&&
   visual.source_epoch>=0&&Array.isArray(visual.material_tags)&&visual.material_tags.length>0&&
   ((p.record_kind===BUILDING&&id(p.decision_id))||
    (p.record_kind===CIVIC&&p.purpose==='public'&&p.decision_id===null&&id(p.civic_access_content_sha256)&&id(p.prior_building_decision_id))),
   'AGC3 typed parcel or visual provenance mismatch');
  lots.set(p.parcel_id,{...p,visual});
 }
 need(lots.size===37&&index.parcels.length===37&&Object.keys(receipt.visual_source_per_parcel).length===37&&
  [...lots.values()].filter(p=>p.record_kind===CIVIC).length===1,'AGC3 exact roster cardinality');
 return {manifest,tiles,lots};
}

// A07 supplies the independently fixed reachable X envelope for each window in whole meters.
// Filter exact closed rational solids, not just parcel centroids; never silently drop a crossing apron.
export function ensembleClosure(root,west,pins){
 const span=pins.windows?.[String(west)];need(span&&[span.x0,span.x1,span.count].every(int)&&span.x0<span.x1,'Unsupported AGC3 window');
 const base=[...root.tiles.values()].filter(t=>t.x>=west&&t.x<west+2),keys=new Set(base.map(t=>t.key));
 const lots=[...root.lots.values()].filter(({bounds_xz_numerator_cm:[a,b,c,d]})=>
  a<=span.x1*1e8&&c>=span.x0*1e8&&b<=600*1e8&&d>=400*1e8);
 for(const p of lots)for(const t of p.required_closed_terrain_chunks)keys.add(t.join(','));
 const tiles=[...keys].sort().map(k=>root.tiles.get(k));
 need(base.length===4&&tiles.length===span.tiles&&tiles.every(Boolean)&&lots.length===span.count,
  'AGC3 complete closed terrain required for every live solid');
 return {tiles,lots};
}
export async function admitEnsembleParcel(p,bytes){
 need(await exact(bytes,PARCEL_BUDGET,p.raw_sha256),'AGC3 typed parcel bytes differ from index');
 const model=parse(bytes),d=model.decision;
 need(model.parcel_id===p.parcel_id&&Array.isArray(model.positions_xzy_cm)&&Array.isArray(model.triangles_with_material)&&
  Array.isArray(model.raw_development_collision_solids)&&model.raw_development_collision_solids.length===p.solid_count&&
  same([...new Set(model.triangles_with_material.map(t=>t[3]))].sort(),p.visual.material_tags),
  'AGC3 draw meshes, material tags or solid count differ from exact receipt');
 if(p.record_kind===CIVIC){
  need(!Object.hasOwn(model,'decision')&&model.schema==='STRATA_A00_DEV_CIVIC_ACCESS_DRAFT_V1'&&
   model.content_sha256===p.civic_access_content_sha256&&model.source_tile_sha256===NATURE_TILE,
   'AGC3 civic type cannot be normalized into ordinary building');
 }else{
  need(model.draw_double_sided===true&&model.a05_admission===null&&model.a07_admission===null&&
   d?.parcel_id===p.parcel_id&&d.source_nature_sha256===NATURE_TILE&&d.decision_id===p.decision_id&&d.purpose===p.purpose&&
   d.source_epoch===p.visual.source_epoch,'AGC3 ordinary source-bound decision mismatch');
 }
 return {parcel:p.parcel_id,sourceHash:p.raw_sha256,model,visual:p.visual,type:p.record_kind,rawBytes:bytes.slice()};
}
export async function verifyEnsembleWindow(input,pins){
 const root=await decodeEnsembleRoot(input,pins),{tiles,lots}=ensembleClosure(root,input.west,pins);
 const list=input.parcelBodies;
 need(Array.isArray(list)&&list.length===lots.length,'AGC3 exact expected lot subset only');
 const byParcel=new Map(list.map(p=>[p.parcel,p.rawBytes]));
 need(byParcel.size===lots.length,'AGC3 duplicate parcel body');
 const buildings=[];
 for(const p of lots)buildings.push(await admitEnsembleParcel(p,byParcel.get(p.parcel_id)));
 return {west:input.west,manifest:root.manifest,tiles,buildings};
}
export function ensemblePacket({west,manifest,tiles,buildings},rev,pins,entryCode){
 need(int(rev)&&rev>=1&&rev<=0xffffffff&&int(west)&&manifest.length===160&&tiles.length===pins.windows[String(west)]?.tiles&&[0,1,2].includes(entryCode)&&
  buildings.length===pins.windows[String(west)]?.count&&id(pins.indexSha256),'AGC3 packet metadata');
 const parts=[manifest,...tiles.map(t=>t.bytes),...buildings.map(p=>p.rawBytes)];
 const total=4+3*32+4+8+4+4+4+parts.reduce((n,b)=>n+4+b.length,0);
 need(total<=RANGE_BUDGET,'AGC3 oversize sealed packet');
 const b=new Uint8Array(total),v=new DataView(b.buffer);let off=0;
 const put=x=>{b.set(x,off);off+=x.length;};
 const u32=n=>{v.setUint32(off,n,true);off+=4;};
 const blob=x=>{u32(x.length);put(x);};
 put(new TextEncoder().encode('AGC3'));put(fromHex(PILOT_CONTEXT));put(fromHex(ENSEMBLE_CONTENT));put(fromHex(pins.indexSha256));
 u32(rev);v.setBigInt64(off,BigInt(west),true);off+=8;u32(entryCode);
 blob(manifest);u32(tiles.length);tiles.forEach(t=>blob(t.bytes));
 u32(buildings.length);buildings.forEach(p=>blob(p.rawBytes));
 need(total===off,'AGC3 packet size agreement');return b;
}
export async function openEnsembleSource({pins,baseURL=location.href,fetchAsset=fetch}={}){
 const here=new URL(baseURL),base=new URL('./successor-input/',here);
 need(here.protocol==='http:'&&['127.0.0.1','localhost'].includes(here.hostname),'Local AGC3 only');
 const [terrainBody,indexBody,receiptBody]=await Promise.all([
  exactRead(new URL('dev-terrain.json',base),100000,PILOT_TERRAIN_BODY,{fetchAsset}),
  exactRead(new URL('agc3-ensemble-index.json',base),64000,pins.indexSha256,{fetchAsset}),
  exactRead(new URL('agc3-ensemble-receipt.json',base),64000,pins.receiptSha256,{fetchAsset})
 ]);
 const root=await decodeEnsembleRoot({terrainBody,indexBody,receiptBody},pins),cache=new Map();
 let bytes=0,loads=0,evictions=0,working=false;
 async function parcel(p,signal){
  let b=cache.get(p.parcel_id);
  if(!b){b=await exactRead(new URL('agc3/'+p.parcel_id+'.json',base),PARCEL_BUDGET,p.raw_sha256,{signal,fetchAsset});loads++;
   while(cache.size>=32||bytes+b.length>9*1024*1024){
    const k=cache.keys().next().value;bytes-=cache.get(k).length;cache.delete(k);evictions++;
   }
   bytes+=b.length;
  }else cache.delete(p.parcel_id);
  cache.set(p.parcel_id,b);return {parcel:p.parcel_id,rawBytes:b.slice()};
 }
 return Object.freeze({
  async window(west,{signal}={}){
   need(!working,'AGC3 only one candidate load in flight');working=true;
   try{
    const c=ensembleClosure(root,west,pins),parcelBodies=[];
    for(const p of c.lots){signal?.throwIfAborted();parcelBodies.push(await parcel(p,signal));}
    return {terrainBody:terrainBody.slice(),indexBody:indexBody.slice(),receiptBody:receiptBody.slice(),west,parcelBodies};
   }finally{working=false;}
  },
  stats:()=>({loads,bytes,evictions,resident:cache.size,working})
 });
}
