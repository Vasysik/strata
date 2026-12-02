// Independently pinned AGC2 source and exact near-closure packet producer.
import {PILOT_CONTEXT,PILOT_WORLD,PILOT_TERRAIN_BODY} from './render/successor-prism-render.mjs';
export const CLUSTER_CONTENT='7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119';
export const CLUSTER_INDEX='954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da';
const NATURE_TILE='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
const INPUT_ZIP='1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17';
const LOT_TSV='941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63';
const TERRAIN_CONTENT='b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896';
const IDX='STRATA_A07_AGC2_CLUSTER_SOURCE_V1';
const ranges=new Map([[-11,[-1100,-970,23]],[-10,[-1000,-880,22]],[-9,[-900,-700,4]]]);
const id=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v);
const safe=Number.isSafeInteger;
const need=(v,m)=>{if(!v)throw Error(m);};
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const b64=x=>Uint8Array.from(atob(x),c=>c.charCodeAt(0));
const unhex=s=>Uint8Array.from(s.match(/../g),x=>parseInt(x,16));
export const sha=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join('');

export async function exactRead(url,max,digest,{signal,fetchAsset=fetch}={}){
 need(id(digest),'Absent independent AGC2 file pin');
 const r=await fetchAsset(url,{signal,redirect:'error',cache:'no-store'});
 need(r.ok&&r.body,'Missing verified AGC2 source');
 const reader=r.body.getReader(),out=new Uint8Array(max);let n=0;
 try{for(;;){const x=await reader.read();if(x.done)break;
  need(n+x.value.length<=max,'AGC2 source exceeds byte limit');out.set(x.value,n);n+=x.value.length;}}
 finally{try{await reader.cancel();}finally{reader.releaseLock();}}
 const b=out.slice(0,n);need(n>0&&await sha(b)===digest,'AGC2 source SHA mismatch');return b;
}

export async function decodeClusterRoot(terrainBytes,indexBytes){
 need(terrainBytes instanceof Uint8Array&&terrainBytes.length<=100000&&await sha(terrainBytes)===PILOT_TERRAIN_BODY,
  'AGC2 exact terrain carrier missing or changed');
 need(indexBytes instanceof Uint8Array&&indexBytes.length===13926&&await sha(indexBytes)===CLUSTER_INDEX,
  'AGC2 exact certified index missing or changed');
 const terrain=parse(terrainBytes),index=parse(indexBytes);
 need(index.schema===IDX&&index.assignment_sha256===LOT_TSV&&index.input_zip_sha256===INPUT_ZIP&&
  index.cluster_content_sha256===CLUSTER_CONTENT&&index.planning_context===PILOT_CONTEXT&&
  index.source_tile_sha256===NATURE_TILE&&index.terrain_carrier_content_sha256===TERRAIN_CONTENT&&index.terrain_source_world_id===PILOT_WORLD,
  'AGC2 index provenance');
 need(terrain.experimental_source_world_id===PILOT_WORLD&&terrain.content_sha256===TERRAIN_CONTENT&&terrain.official_world===false&&
  terrain.engineered_surfaces_present===false&&terrain.chunks.length===8,'AGC2 terrain provenance');
 const manifest=b64(terrain.manifest_b64);need(manifest.length===160,'AGC2 manifest byte count');
 const tiles=new Map(),lots=new Map();
 for(const t of terrain.chunks){
  const [x,z]=t.chunk,raw=b64(t.record_b64);
  need(safe(x)&&x>=-11&&x<=-8&&[4,5].includes(z)&&!tiles.has(x+','+z)&&t.source_A03_tile_sha256===NATURE_TILE&&
   raw.length===1057&&await sha(raw)===t.raw_sha256&&id(t.c1_record_hash),'AGC2 original C1 tile mismatch');
  const v=new DataView(raw.buffer);need(v.getBigInt64(34,true)===BigInt(x)&&v.getBigInt64(42,true)===BigInt(z),'AGC2 terrain coordinate mismatch');
  tiles.set(x+','+z,{key:x+','+z,x,z,kind:10,schema:1,sourceHash:t.c1_record_hash,bytes:raw,near:true,renderLod:0});
 }
 for(const p of index.parcels){
  const b=p.bounds_xz_numerator_cm;
  need(id(p.parcel_id)&&id(p.raw_sha256)&&id(p.decision_id)&&!lots.has(p.parcel_id)&&
   Array.isArray(b)&&b.length===4&&b.every(safe)&&b[0]<b[2]&&b[1]<b[3]&&
   ['housing','workshop','public'].includes(p.purpose)&&safe(p.solid_count)&&p.solid_count>0,'AGC2 certified lot identity');
  lots.set(p.parcel_id,p);
 }
 need(lots.size===37,'AGC2 certified lot count');
 return {manifest,tiles,lots};
}

export function exactClosure(root,west){
 const span=ranges.get(west);need(span,'Unsupported AGC2 window origin');
 const [x0,x1,count]=span,tiles=[...root.tiles.values()].filter(t=>t.x>=west&&t.x<west+2);
 const lots=[...root.lots.values()].filter(({bounds_xz_numerator_cm:[a,b,c,d]})=>
  a<=x1*1e8&&c>=x0*1e8&&b<=600*1e8&&d>=400*1e8);
 need(tiles.length===4&&lots.length===count,'AGC2 incomplete certified near closure');
 return {tiles,lots};
}

async function validateParcel(p,bytes){
 need(bytes instanceof Uint8Array&&bytes.length<=256*1024&&await sha(bytes)===p.raw_sha256,'AGC2 raw parcel body mismatch');
 const model=parse(bytes),d=model.decision;
 need(model.parcel_id===p.parcel_id&&model.a05_admission===null&&model.a07_admission===null&&model.draw_double_sided===true&&
  d.parcel_id===p.parcel_id&&d.source_nature_sha256===NATURE_TILE&&d.decision_id===p.decision_id&&d.purpose===p.purpose&&
  d.access.foot_access_accepted===false&&model.raw_development_collision_solids.length===p.solid_count,
  'AGC2 incoming parcel identity or source did not validate');
 return {parcel:p.parcel_id,sourceHash:p.raw_sha256,model,rawBytes:bytes.slice()};
}

export async function verifyClusterWindow(input){
 const {terrainBody,indexBody,west,parcelBodies}=input,root=await decodeClusterRoot(terrainBody,indexBody);
 const {tiles,lots}=exactClosure(root,west);
 need(Array.isArray(parcelBodies)&&parcelBodies.length===lots.length,'AGC2 exact parcel subset required');
 const byParcel=new Map(parcelBodies.map(p=>[p.parcel,p.rawBytes]));
 need(byParcel.size===lots.length,'AGC2 duplicate parcel body');
 const buildings=[];
 for(const p of lots){buildings.push(await validateParcel(p,byParcel.get(p.parcel_id)));}
 return {west,manifest:root.manifest,tiles,buildings};
}

export function agc2Packet({west,manifest,tiles,buildings},revision){
 const range=ranges.get(west);
 need(range&&safe(revision)&&revision>=1&&revision<=0xffffffff&&manifest.length===160&&tiles.length===4&&buildings.length===range[2],
  'AGC2 wire frame shape');
 const parts=[manifest,...tiles.map(t=>t.bytes),...buildings.map(p=>p.rawBytes)];
 const total=4+3*32+4+8+4+4+parts.reduce((n,b)=>n+4+b.length,0);
 need(total<=4*1024*1024,'AGC2 wire frame exceeds budget');
 const b=new Uint8Array(total),v=new DataView(b.buffer);let off=0;
 const put=x=>{b.set(x,off);off+=x.length;};
 const u32=n=>{v.setUint32(off,n,true);off+=4;};
 const blob=x=>{u32(x.length);put(x);};
 put(new TextEncoder().encode('AGC2'));put(unhex(PILOT_CONTEXT));put(unhex(CLUSTER_CONTENT));put(unhex(CLUSTER_INDEX));
 u32(revision);v.setBigInt64(off,BigInt(west),true);off+=8;
 blob(manifest);u32(tiles.length);tiles.forEach(t=>blob(t.bytes));
 u32(buildings.length);buildings.forEach(p=>blob(p.rawBytes));
 need(total===off,'AGC2 wire frame size mismatch');return b;
}

export async function openClusterSource({baseURL=location.href,fetchAsset=fetch}={}){
 const here=new URL(baseURL),base=new URL('./successor-input/',here);
 need(here.protocol==='http:'&&['127.0.0.1','localhost'].includes(here.hostname),'Local AGC2 only');
 const [terrainBody,indexBody]=await Promise.all([
  exactRead(new URL('dev-terrain.json',base),100000,PILOT_TERRAIN_BODY,{fetchAsset}),
  exactRead(new URL('agc2-cluster-index.json',base),32000,CLUSTER_INDEX,{fetchAsset})]);
 const root=await decodeClusterRoot(terrainBody,indexBody),cache=new Map();
 let bytes=0,loads=0,evictions=0,working=false;
 async function parcel(p,signal){
  let b=cache.get(p.parcel_id);
  if(!b){b=await exactRead(new URL('agc2/'+p.parcel_id+'.json',base),256*1024,p.raw_sha256,{signal,fetchAsset});loads++;
   while(cache.size>=32||bytes+b.length>6*1024*1024){
    const k=cache.keys().next().value;bytes-=cache.get(k).length;cache.delete(k);evictions++;
   }
   bytes+=b.length;
  }else cache.delete(p.parcel_id);
  cache.set(p.parcel_id,b);return {parcel:p.parcel_id,rawBytes:b.slice()};
 }
 return Object.freeze({
  async window(west,{signal}={}){
   need(!working,'AGC2 only one candidate load in flight');working=true;
   try{
    const c=exactClosure(root,west),parcelBodies=[];
    // Sequential endpoints bound the native dev server and never request an absent parcel.
    for(const p of c.lots){signal?.throwIfAborted();parcelBodies.push(await parcel(p,signal));}
    return {terrainBody:terrainBody.slice(),indexBody:indexBody.slice(),west,parcelBodies};
   }finally{working=false;}
  },
  stats:()=>({loads,bytes,evictions,resident:cache.size,working})
 });
}
