// Exact actual author packet; visual decoding only. This module cannot start a game.
import {interiorSha,INTERIOR_DOMAIN} from './interior-admission.mjs';
export const AUTHORED_INTERIOR_SHA='be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2';
export const STATIC_AUTHOR_SHA='d85abd6deebdb063916dd040b8995c8a187d480350199b71dc31bca6e6ef636a';
export const PRIMARY_DOOR='55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce';
const PARCEL='6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f';
const TOWER='2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14';
const DECISION='fca8cd9f87d300d361a97da2d422e81f36077cc35a6eebf414c1537a5ac7c54e';
const TILE='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
const CONTENT='de2aed1a39183b589e3aca2d0f380b4bcede97b4c04d793bf845969c855ef11f';
const need=(v,m)=>{if(!v)throw Error(m);};
const id=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
const text=new TextEncoder();
function compact(v){
 if(v===null||typeof v==='boolean'||typeof v==='number'||typeof v==='string'){
  need(typeof v!=='number'||Number.isSafeInteger(v),'Exact interior part must use integer source coordinates');
  // Match Python ensure_ascii=True; all geometry strings in this producer are ASCII.
  const s=JSON.stringify(v);
  return s.replace(/[^\x00-\x7f]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
 }
 if(Array.isArray(v))return '['+v.map(compact).join(',')+']';
 return '{'+Object.keys(v).sort().map(k=>compact(k)+':'+compact(v[k])).join(',')+'}';
}
const bytes=v=>text.encode(compact(v));
const exactArray=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(Number.isSafeInteger);
function part(v,shape){
 const slots={'pale-weathered-concrete':2,'aged-painted-timber':5,'matte-enamel-fixture':6};
 need(Array.isArray(v?.positions_xzy_cm)&&Array.isArray(v.triangles_with_material)&&Array.isArray(v.raw_development_collision_solids)&&
      v.positions_xzy_cm.every(p=>exactArray(p,3))&&v.triangles_with_material.every(t=>Array.isArray(t)&&t.length===4&&
       t.slice(0,3).every(i=>Number.isSafeInteger(i)&&i>=0&&i<v.positions_xzy_cm.length)&&Object.hasOwn(slots,t[3])),
      'Actual authored static/door geometry and atlas types required');
 const body=bytes(v),solids=bytes(v.raw_development_collision_solids);
 return Promise.all([interiorSha(body),interiorSha(solids)]).then(([bodySha,solidSha])=>({shape,body,solids,bodySha,solidSha}));
}
const authority=new WeakMap();
export async function decodeAuthoredInteriors(input){
 need(input instanceof Uint8Array&&input.byteLength===483175,'Exact authored tower stage body length');
 const b=input.slice();need(await interiorSha(b)===AUTHORED_INTERIOR_SHA,'Exact authored tower stage SHA mismatch');
 const s=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
 need(s.schema==='STRATA_A05_DEV_HEAVY_APARTMENTS_V1'&&s.base_decision_id===DECISION&&s.base_raw_sha256===TOWER&&
      s.parcel_id===PARCEL&&s.source_nature_sha256===TILE&&s.content_sha256===CONTENT&&s.source_epoch===3&&
      s.apartments.length===14&&s.rooms.length===78&&s.portals.length===70,'Exact authored tower scene lineage');
 const roomIds=new Set(s.rooms.map(r=>r.room_id));
 need(roomIds.size===s.rooms.length,'Authored room IDs must not be ambiguous');
 const result=await part(s.static_overlay,'static');
 need(result.bodySha===STATIC_AUTHOR_SHA&&s.static_overlay.positions_xzy_cm.length===2576&&
      s.static_overlay.triangles_with_material.length===3864&&s.static_overlay.raw_development_collision_solids.length===322,
      'Wrong authored room/fixture solids and triangles');
 const leaves=new Map();
 for(const r of s.portals){
  need(id(r.door_id)&&!leaves.has(r.door_id)&&roomIds.has(r.from)&&roomIds.has(r.to)&&
       r.default_state==='open'&&r.xz_denominator===1e6&&exactArray(r.hinge_xz_numerator_cm,2)&&
       exactArray(r.y_range_cm,2)&&r.conservative_sweep_xz_numerator_cm.length===4&&
       r.conservative_sweep_xz_numerator_cm.every(p=>exactArray(p,2)),
       'Door is not source-anchored to its two rooms');
  leaves.set(r.door_id,{from:r.from,to:r.to,defaultState:r.default_state,
      open:await part(r.state_payloads.open,'open'),closed:await part(r.state_payloads.closed,'closed')});
 }
 const p=leaves.get(PRIMARY_DOOR);
 need(p.open.bodySha==='896239596d3d404d61d95b1c69500ca393330b7002329411d3400443ad77bd90'&&
      p.closed.bodySha==='f83e92926b404ef6d3cff3185918df13c9b43f70f5d4ea0f465e8d206262e207',
      'Exact ground-door state pins missing');
 const view=Object.freeze({domain:INTERIOR_DOMAIN,overlaySourceSha256:AUTHORED_INTERIOR_SHA,canonicalWorld:false,
  apartmentCount:14,rooms:roomIds.size,doorCount:leaves.size});
 authority.set(view,{result,leaves});return view;
}
// For A02 analysis or an independently admitted fixed selector. Do not call
// this directly from the running game; interior-admission checks A07 separately.
export function authoredComponents(view,selection){
 const a=authority.get(view);
 need(a&&selection instanceof Map&&selection.size===a.leaves.size,'All authored portal states must be selected explicitly');
 const fixed=new Map();
 for(const [id,d] of a.leaves){
  const state=selection.get(id);
  need(state==='open'||state==='closed','No guessed door state');
  const p=d[state];
  fixed.set(id,{id,roomFrom:d.from,roomTo:d.to,state,bytes:p.body.slice(),bodySha:p.bodySha,solidSha:p.solidSha});
 }
 return {staticMesh:a.result.body.slice(),staticVisualSha256:a.result.bodySha,staticSolidSha256:a.result.solidSha,leaves:fixed};
}
export function explicitOpenVariantForProjectionOnly(view,close){
 const a=authority.get(view);need(a&&(close===null||close===PRIMARY_DOOR),'Only the two authored QA fixture selections permitted');
 return new Map([...a.leaves.keys()].map(id=>[id,id===close?'closed':'open']));
}
