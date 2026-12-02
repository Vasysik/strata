import {fixedLoads,westBounds} from './west-fixed-houses.mjs';
import {exactRead} from './successor-agc2-source.mjs';
import {decodeEnsembleRoot,admitEnsembleParcel,ENSEMBLE_INDEX,ENSEMBLE_CONTENT,ENSEMBLE_RECEIPT} from './successor-ensemble-source.mjs';
import {PILOT_CONTEXT,PILOT_TERRAIN_BODY} from './render/successor-prism-render.mjs';
import {AUTHORED_INTERIOR_SHA} from './agc4-interior-layer.mjs';
export const AGW2_WASM='c89a485de0b31435cec52042265f6472ee9f25124cfc86368b396bfef5ad5f73';
export const TOWER='6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f';
export const HISTORIC='08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3';
export const HISTORIC_RAW='319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32';
export const CUT='c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9';
export const LOWER='0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b';
export const UPPER='fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305';
export const HOST_ORIGINAL='3ec1ada9ddba26a28d8d2799131fc21f4364e3386d9bb6ee0cf2ab254e6c01ae';
const windows=Object.freeze({
 '-12':Object.freeze({x0:-1100,x1:-1000,tiles:3,count:15,near:2614,heavy:0,historic:0,cut:0,b481:457,h736:0}),
 '-11':Object.freeze({x0:-1020,x1:-970,tiles:4,count:13,near:1496,heavy:48,historic:253,cut:0,b481:0,h736:0}),
 '-10':Object.freeze({x0:-980,x1:-900,tiles:3,count:15,near:3113,heavy:392,historic:0,cut:0,b481:0,h736:480}),
 '-9':Object.freeze({x0:-910,x1:-700,tiles:6,count:6,near:820,heavy:0,historic:0,cut:94,b481:0,h736:0}),
});
const ROOT=Object.freeze({schema:'strata-a10-agc3-ensemble-local-v1',terrainSha256:PILOT_TERRAIN_BODY,
 indexSha256:ENSEMBLE_INDEX,receiptSha256:ENSEMBLE_RECEIPT});
const ensure=(v,m)=>{if(!v)throw Error(m)};
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const includes=(a,id)=>a.some(p=>p.parcel===id);
const hex=s=>Uint8Array.from(s.match(/../g),x=>parseInt(x,16));
export const westWindow=w=>windows[String(w)];
export async function openWestUnified({url,fetchAsset=fetch}){
 ensure(url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname),'AGW2 is local DEV');
 const below=new URL('./successor-input/',url);
 const load=(name,n,h,signal)=>exactRead(new URL(name,below),n,h,{signal,fetchAsset});
 const [terrainBody,indexBody,receiptBody]=await Promise.all([
  load('dev-terrain.json',64000,PILOT_TERRAIN_BODY),load('agc3-ensemble-index.json',64000,ENSEMBLE_INDEX),
  load('agc3-ensemble-receipt.json',64000,ENSEMBLE_RECEIPT)]);
 const root=await decodeEnsembleRoot({terrainBody,indexBody,receiptBody},ROOT);
 const cache=new Map();let cachedBytes=0,loads=0,evictions=0,working=false;
 const checked=new Map();
 async function artifact(name,n,hash,signal){
  if(checked.has(name))return checked.get(name).slice();
  const b=await load(name,n,hash,signal);checked.set(name,b);return b.slice();
 }
 function closure(west){
  const w=westWindow(west);ensure(w,'Unknown west city window');
  const tiles=new Set([...root.tiles.values()].filter(t=>t.x*100<w.x1&&(t.x+1)*100>w.x0).map(t=>t.key));
  const lots=[...root.lots.values()].filter(p=>{const [a,b,c,d]=westBounds(p.parcel_id,p.bounds_xz_numerator_cm);return a<=w.x1*1e8&&c>=w.x0*1e8&&b<=600e8&&d>=400e8;});
  for(const p of lots)for(const t of p.required_closed_terrain_chunks)tiles.add(t.join(','));
  const cut=tiles.has('-9,5');
  if(cut)for(const k of ['-10,5','-9,4','-8,5'])tiles.add(k);
  const selected=[...tiles].sort().map(k=>root.tiles.get(k));
  ensure(selected.every(Boolean)&&selected.length===w.tiles&&lots.length===w.count&&cut===!!w.cut,'Exact independent AGW2 tile and parcel closure differs');
  return {cut,lots,tiles:selected};
 }
 async function parcel(p,signal){
  const id=p.parcel_id;let raw=cache.get(id);
  if(raw)cache.delete(id);else {
   raw=await load('agc3/'+id+'.json',512*1024,p.raw_sha256,signal);loads++;
   while(cache.size>=32||cachedBytes+raw.length>9*1024*1024){
    const k=cache.keys().next().value;cachedBytes-=cache.get(k).length;cache.delete(k);evictions++;
   }
   cachedBytes+=raw.length;
  }
  cache.set(id,raw);return admitEnsembleParcel(p,raw);
 }
 return {
  async window(west,{signal}={}){
   ensure(!working,'Only one AGW2 render candidate in flight');working=true;
   try{
    const {cut,lots,tiles}=closure(west),buildings=[];
    for(const p of lots)buildings.push(await parcel(p,signal));
    const [heavy,historic,edited,fixed]=await Promise.all([
     includes(buildings,TOWER)?artifact('authored-interiors.json',512*1024,AUTHORED_INTERIOR_SHA,signal):null,
     includes(buildings,HISTORIC)?artifact('historic-08da.json',141320,HISTORIC_RAW,signal):null,
     cut?Promise.all([artifact('hillside-cut.json',19665,CUT,signal),artifact('hillside-lower.json',27031,LOWER,signal),
       artifact('hillside-upper.json',56350,UPPER,signal)]):null,fixedLoads(buildings,west,artifact,signal)]);
    ensure(!!heavy===!!westWindow(west).heavy&&!!historic===!!westWindow(west).historic,'Wrong local overlay closure');
    return {west,manifest:root.manifest,tiles,buildings,heavy,historic,fixed,edited,cutObjects:edited?.map(parse),historicObject:historic?parse(historic):null};
   }finally{working=false;}
  },
  stats(){return {cachedBytes,loads,evictions,cachedParcels:cache.size,overlaySets:checked.size}}
 };
}
export function unifiedPacket(input,revision,states,entry=3){
 const w=westWindow(input.west);
 ensure(w&&input.tiles.length===w.tiles&&input.buildings.length===w.count&&[1,2].includes(states?.heavy)&&[1,2].includes(states?.historic)&&
  Number.isInteger(revision)&&revision>0&&revision<=0xffffffff&&Number.isInteger(entry)&&entry>=0&&entry<=4,'AGW2 exact local packet metadata');
 const parts=[input.manifest,...input.tiles.map(t=>t.bytes),...input.buildings.map(p=>p.rawBytes),input.heavy,input.historic,...input.fixed.map(h=>h.bytes),...(input.edited??[])].filter(Boolean);
 const total=132+parts.reduce((n,b)=>n+4+b.length,0);
 ensure(total<=4*1024*1024,'AGW2 4 MiB physics input budget');
 const out=new Uint8Array(total),v=new DataView(out.buffer);let off=0;
 const put=x=>{out.set(x,off);off+=x.length};
 const u32=n=>{v.setUint32(off,n,true);off+=4};
 const blob=b=>{u32(b.length);put(b)};
 put(new TextEncoder().encode('AGW2'));for(const h of [PILOT_CONTEXT,ENSEMBLE_CONTENT,ENSEMBLE_INDEX])put(hex(h));
 u32(revision);v.setBigInt64(off,BigInt(input.west),true);off+=8;u32(entry);u32(states.heavy);u32(states.historic);
 blob(input.manifest);u32(input.tiles.length);input.tiles.forEach(t=>blob(t.bytes));u32(input.buildings.length);input.buildings.forEach(p=>blob(p.rawBytes));
 for(const extra of [input.heavy,input.historic,...input.fixed.map(h=>h.bytes),...(input.edited??[])].filter(Boolean))blob(extra);
 ensure(off===total,'AGW2 byte transport exact size');return out;
}
export function verifyWestActive(read,w,states,entry=3){
 const c=westWindow(w);
 for(const [f,n] of [[8,1],[9,w],[10,c.near],[11,entry],[12,states.heavy],[13,c.heavy],[14,states.historic],
  [16,c.cut?1:0],[17,c.cut],[18,c.historic],[20,c.tiles],[24,c.b481],[25,c.h736]])ensure(read(f)===n,'AGW2 exact live counterpart not verified: field '+f);
}
