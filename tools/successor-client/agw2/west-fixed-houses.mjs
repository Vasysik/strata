/* Paired A05 A07 fixed-open west homes; do not create dynamic controls here. */
import {exactRead,sha} from './successor-agc2-source.mjs';
const source='source exterior mesh had no intermediate decks; retained byte-for-byte';
const mat={'pale-weathered-concrete':2,'poured-concrete':1,'matte-enamel-fixture':6,'stained-concrete':3,'aged-painted-timber':5,'weathered-entrance-timber':5};
const need=(b,m)=>{if(!b)throw Error(m)};
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
export const FIXED=Object.freeze([
 Object.freeze({parcel:'736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641',west:-10,n:307002,sha:'9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89',bounds:[-96495640000,55456000000,-95423360000,57043000000],count:480,static:239,leaves:36,front:'c0c5793b6b3fd1c05269ca7e92be98a0d626f108760c08b43fc451be7692c5f6'}),
 Object.freeze({parcel:'b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f',west:-12,n:281857,sha:'6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402',bounds:[-104351320000,50456000000,-103425680000,52043000000],count:457,static:221,leaves:31,front:'aabe65a51d4df18310813ef607b112f1235a8882c82b4955153f601bfc95fc72'}),
]);
export const westBounds=(id,b)=>FIXED.find(h=>h.parcel===id)?.bounds??b;
export async function fixedLoads(lots,west,artifact,signal){
 const selected=FIXED.filter(h=>lots.some(x=>x.parcel===h.parcel));
 return Promise.all(selected.map(async h=>{
  need(h.west===west,'Exact fixed home cannot be present in an uncertified West working set');
  const bytes=await artifact('agw2-house-'+h.parcel.slice(0,4)+'.json',h.n,h.sha,signal),o=parse(bytes),base=lots.find(x=>x.parcel===h.parcel);
  need(bytes.length===h.n&&o.parcel_id===h.parcel&&o.base_raw_sha256===base.sourceHash&&o.source_visual_deck_replacement===source&&o.floors===5&&
   o.removed_collider_record_sha256.length===4&&new Set(o.removed_collider_record_sha256).size===4&&o.raw_development_collision_solids.length===h.static&&
   o.doors.length===h.leaves&&o.doors[0].door_id===h.front&&o.doors.every(d=>d.default_state==='open'&&d.fixed_states_only===true),
   'Exact fixed house/open contact profile mismatch');
  return {pin:h,bytes,record:o};
 }));
}
function mesh(s,bounds,max){
 const v=s.positions_xzy_cm,f=s.triangles_with_material,pr=s.raw_development_collision_solids;
 need(pr.length<=max&&v.length===8*pr.length&&f.length===12*pr.length,'Exact fixed West prism roster');
 const o=[Math.floor(bounds[0]/1e10)*10000,0,Math.floor(bounds[1]/1e10)*10000],min=[Infinity,Infinity,Infinity],max3=[-Infinity,-Infinity,-Infinity];
 const p=pr.flatMap((q,i)=>{
  need(q.xz_denominator===1e6&&q.corners_xz_numerator_cm.length===4&&q.y_range_cm.length===2,'Exact fixed home rational geometry');
  return q.y_range_cm.flatMap((y,top)=>q.corners_xz_numerator_cm.map(([xr,zr],k)=>{
   const x=xr/1e6,z=zr/1e6,t=[x,z,y];
   need(xr>=bounds[0]&&xr<=bounds[2]&&zr>=bounds[1]&&zr<=bounds[3]&&v[8*i+4*top+k].every((d,j)=>Number.isSafeInteger(d)&&Math.abs(d-t[j])<=.5000001),'AGW2 exact GPU geometry outside authored collider or front stoop extent');
   return [(x-o[0])/100,y/100,(z-o[2])/100];
  }));
 });
 const a=[];
 for(const [i,[ea,eb,ec,tag]] of f.entries()){
  const lo=Math.floor(i/12)*8;
  need(Object.hasOwn(mat,tag)&&[ea,eb,ec].every(id=>Number.isSafeInteger(id)&&id>=lo&&id<lo+8),'AGW2 original material and indexed topology');
  const [s,t,w]=[p[ea],p[eb],p[ec]],u=t.map((x,k)=>x-s[k]),v=w.map((x,k)=>x-s[k]);
  const cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],d=Math.hypot(...cross);
  need(d>1e-8,'AGW2 zero area rendered collider');
  for(const v of [s,t,w]){
   v.forEach((x,k)=>{min[k]=Math.min(min[k],x);max3[k]=Math.max(max3[k],x)});
   a.push(...v,...cross.map(x=>x/d),mat[tag]);
  }
 }
 return {data:Float32Array.from(a),origin:o.map(BigInt),min,max:max3};
}
const order=x=>Array.isArray(x)?x.map(order):x!==null&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,order(x[k])])):x;
export async function projectFixedHouse({record:o,pin:h},generation,page,emit){
 const meta={stageId:h.sha,sourceOverlaySha256:h.sha,materialPage:page,interiorRevision:generation};
 emit(mesh(o,h.bounds,h.static),{...meta,kind:'successor-interior-static',sourceHash:h.sha,doorId:null,doorState:null});
 for(const d of o.doors){
  const p=d.state_payloads.open;
  need(p.raw_development_collision_solids.length===1,'AGW2 every held-open leaf must have one authentic prism');
  emit(mesh(p,h.bounds,1),{...meta,kind:'successor-interior-leaf',sourceHash:await sha(new TextEncoder().encode(JSON.stringify(order(p)))),doorId:d.door_id,doorState:'open'});
 }
}
export function verifyFixedGPU(a){
 for(const h of FIXED){
  const rows=a.batches.filter(b=>b.sourceOverlaySha256===h.sha);
  if(!rows.length)continue;
  need(rows.length===h.leaves+1&&rows.filter(b=>b.kind==='successor-interior-leaf').every(r=>r.doorState==='open'&&r.count===36)&&
   rows.find(b=>b.doorId===h.front)?.doorState==='open'&&rows.find(b=>b.kind==='successor-interior-static')?.count===h.static*36,
   'AGW2 fixed-open source rosters differ from GPU readback');
 }
}
