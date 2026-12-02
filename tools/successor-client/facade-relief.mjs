// Optional real 08da relief, exact A00 parcel and aperture context. No collision/fire logic.
import {exactRead,sha} from './successor-agc2-source.mjs';
export const FACADE_RAW='9aef4a3f757fd9907f523cf2136092d4f3c98661f44c4d25f57fa73a3f465e4d';
const CONTENT='9b1ba1b49433089e6d7c5360f2fa61f32fc659f53053b91e230e1d3c1af6b990';
const PARCEL='08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3';
const BASE='0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb';
const HOUSE='319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32';
const mat={'painted-timber-jamb':1,'painted-timber-lintel':1,'sloped-sill-metal-front':2,'precast-concrete-entry-canopy':3,'short-canopy-bracket':4};
const need=(v,m)=>{if(!v)throw Error(m)};
const rat=s=>{
 need(typeof s==='string'&&/^-?\d{1,28}(?:\/[1-9]\d{0,27})?$/.test(s),'Exact source facade XYZ');
 const [n,d='1']=s.split('/');return Number(BigInt(n))/Number(BigInt(d));
};
export async function fetchFacade(url,fetchAsset){
 const bytes=await exactRead(new URL('./successor-input/historic-facade-relief.json',url),96564,FACADE_RAW,{fetchAsset});
 const r=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
 need(r.schema==='STRATA_A00_DEV_FACADE_RELIEF_V1'&&r.content_sha256===CONTENT&&r.parcel_id===PARCEL&&
  r.base_raw_sha256===BASE&&r.interior_raw_sha256===HOUSE&&r.render_only===true&&r.collision_records_added===0&&
  r.source_openings_modified===false&&r.source_placement_modified===false&&r.triangles_with_material.length===1428&&
  Object.values(r.materials).reduce((a,b)=>a+b,0)===119&&r.supported_canopy.depth_from_original_face_cm===62,
  'Exact aperture-bound one-house source relief only');
 return Object.freeze({r});
}
let pagePromise;
function facadePage(){
 return pagePromise??=(async()=>{
  const albedo=new Uint8Array(408*204*4),roughness=new Uint8Array(408*204);
  const pal=[[114,86,60],[108,117,119],[153,145,124],[112,107,94],[108,107,99],[126,122,111]];
  for(let y=0;y<204;y++)for(let x=0;x<408;x++){
   const i=y*408+x,j=x/68|0,u=Math.max(0,Math.min(63,x%68-2)),v=Math.max(0,Math.min(63,y%68-2));
   let d=(Math.imul(u+17,19349663)^Math.imul(v+5,73856093)^Math.imul(j+91,83492791))>>>0;
   const a=(d%7)-3,w=Math.round(3*Math.sin((v+Math.cos(u*.35)*2)*.43));
   const c=pal[j].map(q=>q+a+w+(j===0&&[0,63].includes(u)?-10:0));
   albedo.set([...c,255],i*4);roughness[i]=[211,147,228,220,223,213][j]+a;
  }
  return {albedo,roughness,row:2,albedoSha256:await sha(albedo),roughnessSha256:await sha(roughness)};
 })();
}
export async function appendFacade(base,token){
 if(!token)return base;
 // It may not outlive its original exterior and independently admitted building overlay in unified windows.
 const {r}=token,original=base.chunks.filter(c=>c.kind==='successor-exterior'&&c.parcel===PARCEL);
 if(!original.length)return base;
 need(original.length===1&&original[0].sourceHash===BASE&&
  base.chunks.some(c=>c.kind==='successor-interior-static'&&c.sourceOverlaySha256===HOUSE),'Facade placement missing exact original and interiors');
 need(base.atlas.pages.length<32&&base.verts.byteLength+1428*3*28<=8*1024*1024,'Facade must stay within existing GPU budgets');
 const origin=[-100000n,0n,50000n];
 const vertices=r.positions_xyz_rational_cm.map(p=>{
  need(p.length===3,'Exact source facade point triple');
  const [x,y,z]=p.map(rat);need(x>=-100000&&x<-90000&&z>=50000&&z<60000&&y>76000&&y<79000,'Facade on original supported parcel');
  return [x/100+1000,y/100,z/100-500];
 });
 const data=[],min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 for(const [ia,ib,ic,tag] of r.triangles_with_material){
  const a=vertices[ia],b=vertices[ib],c=vertices[ic];
  need(a&&b&&c&&Object.hasOwn(mat,tag),'Facade exact material/triangle');
  const u=b.map((q,j)=>q-a[j]),v=c.map((q,j)=>q-a[j]),n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],l=Math.hypot(...n);
  need(l>1e-8,'Facade source degenerate triangle');
  for(const p of [a,b,c]){
   p.forEach((x,j)=>{min[j]=Math.min(x,min[j]);max[j]=Math.max(x,max[j])});
   data.push(...p,...n.map(z=>z/l),mat[tag]);
  }
 }
 const verts=new Float32Array(base.verts.length+data.length);verts.set(base.verts);verts.set(data,base.verts.length);
 const pages=[...base.atlas.pages,await facadePage()];
 return {...base,verts,chunks:[...base.chunks,{kind:'facade-relief',sourceHash:FACADE_RAW,parcel:PARCEL,near:true,
  first:base.verts.length/7,count:data.length/7,slot:base.chunks.length,origin,min,max,materialPage:pages.length}],
  atlas:{...base.atlas,pages},sourceHashes:[...base.sourceHashes,FACADE_RAW]};
}
