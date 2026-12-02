
import {decodeAuthoredInteriors,authoredComponents,explicitOpenVariantForProjectionOnly,PRIMARY_DOOR,AUTHORED_INTERIOR_SHA} from './authored-interior-source.mjs';
import {authoredInteriorPage} from './interior-materials.mjs';
import {exterior} from './render/successor-prism-render.mjs';
const require=(ok,m)=>{if(!ok)throw Error(m)};
const TOWER='6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f', RAW='2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14';
const slots={'pale-weathered-concrete':2,'aged-painted-timber':5,'matte-enamel-fixture':6};
const approved=new WeakMap();
export {AUTHORED_INTERIOR_SHA};
export const nearCount=w=>({[-11]:48,[-10]:392,[-9]:0})[w];
export function tower(body){const p=body.buildings.filter(x=>x.parcel===TOWER);require(p.length<=1&&(!p.length||p[0].sourceHash===RAW),'Wrong tower contact roster');return !!p.length;}
export async function bindInterior(raw,variant){
 require([1,2].includes(variant),'Invalid fixed door variant');
 const view=await decodeAuthoredInteriors(raw), token=Object.freeze({variant});
 approved.set(token,{raw:raw.slice(),p:authoredComponents(view,explicitOpenVariantForProjectionOnly(view,variant===2?PRIMARY_DOOR:null))});
 return token;
}
// Identity/targeting only; A07 exclusively controls distance, sweep and pose authorization.
export function doorTarget(token){
 const {raw}=approved.get(token),p=JSON.parse(new TextDecoder().decode(raw)).portals.find(p=>p.door_id===PRIMARY_DOOR);
 require(p&&p.interaction_anchor_xz_numerator_cm.length===2&&p.xz_denominator===1e6,'Exact 00A interaction anchor required');
 const [x,z]=p.interaction_anchor_xz_numerator_cm.map(v=>v/1e8);
 return Object.freeze({id:p.door_id,x,z,yRange:Object.freeze(p.y_range_cm.map(v=>v/100))});
}
export function packet5(base,token,body){const out=packet4(base,token,body);out.set([65,71,68,53],0);return out;}
export function packet4(base,token,body){
 const {raw}=approved.get(token),v=tower(body)?raw:null;
 require(new TextDecoder().decode(base.subarray(0,4))==='AGC3','Bad AGC4 predecessor');
 const out=new Uint8Array(base.length+4+(v?v.length+4:0)), dv=new DataView(out.buffer);
 require(out.length<=4*1024*1024,'AGC4 packet bound');
 out.set(base.subarray(0,116));out[3]=52;dv.setUint32(116,token.variant,true);out.set(base.subarray(116),120);
 if(v){dv.setUint32(base.length+4,v.length,true);out.set(v,base.length+8)}return out;
}
export function active4(read,token,body){
 const hit=tower(body);
 require(read(12)===(hit?token.variant:0)&&read(13)===(hit?nearCount(body.west):0),'AGC4 sealed contacts mismatch');
}
export async function projectInterior(base,{token,west,generation}){
 const {p}=approved.get(token), page=await authoredInteriorPage(AUTHORED_INTERIOR_SHA),pages=base.atlas.pages.concat(page);
 const [lo,hi]=west===-11?[-1100,-970]:west===-10?[-1000,-880]:[-900,-700];
 let retained=0,n=base.verts.length;
 const pieces=[base.verts],chunks=[...base.chunks], src=[{bytes:p.staticMesh,bodySha:p.staticVisualSha256},...p.leaves.values()];
 for(const s of src){
  const {positions_xzy_cm,triangles_with_material,raw_development_collision_solids:solids}=JSON.parse(new TextDecoder().decode(s.bytes));
  require(positions_xzy_cm.length===8*solids.length&&triangles_with_material.length===12*solids.length,'Interior mesh/solid correspondence');
  const pos=[],tri=[];
  for(const [i,z] of solids.entries()){
   const p=z.corners_xz_numerator_cm,xs=p.map(v=>v[0]),zs=p.map(v=>v[1]);
   require(z.xz_denominator===1e6,'Interior solid denominator');
   for(let j=0;j<8;j++)require(positions_xzy_cm[8*i+j].every((v,k)=>v===(k===2?z.y_range_cm[j>>2]:Math.floor(p[j%4][k]/1e6))),'Interior exact visual prism mismatch');
   if(Math.min(...xs)>hi*1e8||Math.max(...xs)<lo*1e8||Math.min(...zs)>600e8||Math.max(...zs)<400e8)continue;
   const off=pos.length,first=i*8;retained++;pos.push(...positions_xzy_cm.slice(first,first+8));
   for(const [a,b,c,m] of triangles_with_material.slice(i*12,i*12+12)){
    require([a,b,c].every(t=>t>=first&&t<first+8),'Cross-prism interior triangle');tri.push([a-first+off,b-first+off,c-first+off,m]);
   }
  }
  if(!tri.length)continue;
  const mesh=exterior({positions_xzy_cm:pos,triangles_with_material:tri},{materialId:slots,maxFaces:16000});
  chunks.push({kind:s.id?'successor-interior-leaf':'successor-interior-static',sourceHash:s.bodySha,doorId:s.id??null,doorState:s.state??null,
   interiorRevision:generation,stageId:AUTHORED_INTERIOR_SHA,sourceOverlaySha256:AUTHORED_INTERIOR_SHA,near:true,
   first:n/7,count:mesh.data.length/7,slot:chunks.length,materialPage:pages.length,origin:mesh.origin,min:mesh.min,max:mesh.max});
  pieces.push(mesh.data);n+=mesh.data.length;
 }
 require(retained===nearCount(west)&&n*4<=8*1024*1024,'A02/A07 interior coverage or memory disagrees');
 const verts=new Float32Array(n);let off=0;for(const p of pieces){verts.set(p,off);off+=p.length}
 return {...base,verts,chunks,atlas:{...base.atlas,pages}};
}
