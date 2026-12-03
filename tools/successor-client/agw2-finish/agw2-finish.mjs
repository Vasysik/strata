// Render-only, empty glass admission; the original collision packet is never touched.
import {exactRead,sha} from './successor-agc2-source.mjs';
import {PINS} from './agw2-finish-pins.mjs';
const need=(b,m)=>{if(!b)throw Error('AGW2 finish: '+m)};
const isRender=k=>k==='agw2-interior-finish'||k==='agw2-exterior-finish';
const PALETTES={
 '08da':[[[126,119,106],[184,175,154],[134,132,116],[149,129,83],[110,90,68],[162,152,128]],[[114,86,60],[108,117,119],[153,145,124],[112,107,94],[108,107,99],[126,122,111]]],
 'b481':[[[127,137,123],[176,184,158],[136,139,121],[118,133,98],[127,117,92],[157,156,132]],[[105,127,112],[102,121,119],[149,152,136],[107,119,104],[115,115,107],[119,128,115]]],
 '736c':[[[127,108,93],[192,170,141],[140,124,111],[158,130,86],[141,109,79],[137,100,67]],[[128,95,74],[126,110,99],[154,135,118],[114,103,91],[113,103,94],[128,110,91]]]
};
async function material(key,side){
 const pal=PALETTES[key][side],albedo=new Uint8Array(408*204*4),roughness=new Uint8Array(408*204);
 for(let y=0;y<204;y++)for(let x=0;x<408;x++){const j=x/68|0,i=y*408+x,u=Math.max(0,Math.min(63,x%68-2)),v=Math.max(0,Math.min(63,y%68-2));
  const n=((Math.imul(u+17,19349663)^Math.imul(v+5,73856093)^Math.imul(j+91,83492791))>>>0)%11-5;
  const w=Math.round(2*Math.sin((v+Math.cos(u*.35)*2)*.43))+(j===4&&u===0?-8:0);
  albedo.set([...pal[j].map(k=>k+w+n),255],i*4);roughness[i]=[211,210,224,205,192,185][j]+n;
 }
 return {albedo,roughness,row:2,albedoSha256:await sha(albedo),roughnessSha256:await sha(roughness)};
}
const num=s=>{need(typeof s==='string'&&/^-?\d+(?:\/[1-9]\d*)?$/.test(s),'bad source rational');let [n,d='1']=s.split('/');return Number(BigInt(n))/Number(BigInt(d));};
function id(tag,side){
 if(side){if(/^painted-timber-(jamb|lintel)/.test(tag))return 1;if(/^sloped-sill-metal-front/.test(tag))return 2;if(tag==='precast-concrete-entry-canopy')return 3;if(tag==='short-canopy-bracket')return 4;}
 else{
  if(/terrazzo|linoleum/.test(tag))return 6;
  if(/sash|pantry-return/.test(tag))return 5;
  if(/stone-window-sill|kitchen-return/.test(tag))return 3;
  if(/dado|enamel|oilwash/.test(tag))return 4;
  if(/plaster|chalk|sage|limewash|faded-upper/.test(tag))return 2;
 }
 throw Error('Unauthored finish material '+tag);
}
function range(sections,origin,side,bounds){
 const out=[],min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 for(const sec of sections){
  const vertices=side?sec.positions_xyz_rational_cm.map(v=>v.map(num)):sec.vertices_xzy_mixed_cm.map(([x,z,y])=>[x/1e6,y,z/1e6]);
  const p=vertices.map(v=>{need(v.every((x,j)=>Number.isFinite(x)&&x>=bounds[j]&&x<=bounds[j+3]),'bounds');
    return v.map((x,j)=>(x-origin[j])/100);});
  for(const [ia,ib,ic,m] of sec.triangles_with_material){const a=p[ia],b=p[ib],c=p[ic];need(a&&b&&c,'topology');
   const u=b.map((x,i)=>x-a[i]),v=c.map((x,i)=>x-a[i]),n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],l=Math.hypot(...n),material=id(m,side);
   need(l>1e-8,'degenerate finish triangle');
   for(const q of [a,b,c]){q.forEach((v,j)=>{min[j]=Math.min(v,min[j]);max[j]=Math.max(v,max[j]);});out.push(...q,...n.map(x=>x/l),material);}
  }
 }
 return {data:Float32Array.from(out),min,max,origin:origin.map(BigInt)};
}
async function load(url,fetchAsset,k){
 const t=PINS[k],b=await exactRead(new URL('./successor-input/agw2-finish-'+k+'.json',url),t.n,t.bundle,{fetchAsset});need(b.length===t.n,'bundle length');
 const o=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b)),s=o.interior,f=o.facade;
 need(o.schema==='STRATA_AGW2_RENDER_ONLY_FINISH_V1'&&o.parcel===t.parcel&&s.parcel===t.parcel&&f.parcel_id===t.parcel&&s.base_raw_sha256===t.base&&f.base_raw_sha256===t.base&&s.house_raw_sha256===t.house&&f.interior_raw_sha256===t.house&&o.interior_raw_sha256===t.inside&&o.facade_raw_sha256===t.outside&&o.collision_added===false,'wrong exact closure');
 need(s.route_collision_unchanged&&!s.raw_door_leaf_or_stair_mesh_replacement&&!s.physically_admitted_glazing&&s.raw_development_collision_solids.length===0&&f.render_only&&f.collision_records_added===0&&!f.source_openings_modified&&!f.source_placement_modified&&s.measured_window_spans.length===t.windows&&s.roof_soffit_world_y_cm===t.roof&&s.verified_ground_top_plane_cm===t.floor,'render-only gate');
 const sections=[s.opaque,...(s.service_door_reveals?[s.service_door_reveals]:[])];const groups=await Promise.all([sections,[f]].map(async(v,side)=>({...range(v,t.origin,side,t.bounds),kind:side?'agw2-exterior-finish':'agw2-interior-finish',sourceHash:side?t.outside:t.inside,page:await material(k,side)})));
 need(groups.every((g,i)=>g.data.length===21*t.faces[i]),'exact triangle count');
 return {key:k,...t,groups};
}
export function loader(url,fetchAsset){
 const promises=new Map();
 return async input=>Promise.all(Object.entries(PINS).filter(([,p])=>input.buildings.some(b=>b.parcel===p.parcel)&&
  (p.parcel===input.historicObject?.parcel_id||input.fixed.some(h=>p.parcel===h.pin.parcel))).map(([k])=>{
  if(!promises.has(k))promises.set(k,load(url,fetchAsset,k).catch(e=>{promises.delete(k);throw e;}));
  return promises.get(k);
 }));
}
export function attach(base,tokens){
 if(!tokens?.length)return base;
 const pieces=[base.verts],chunks=base.chunks.slice(),pages=base.atlas.pages.slice();let len=base.verts.length;
 for(const t of tokens){need(chunks.filter(x=>x.kind==='successor-exterior'&&x.parcel===t.parcel&&x.sourceHash===t.base).length===1&&chunks.filter(x=>x.kind==='successor-interior-static'&&x.sourceOverlaySha256===t.house).length===1,'unpaired exact live house');
  for(const {data,kind,sourceHash,page,origin,min,max} of t.groups){pages.push(page);chunks.push({kind,sourceHash,parcel:t.parcel,near:true,slot:chunks.length,first:len/7,count:data.length/7,materialPage:pages.length,origin,min,max});pieces.push(data);len+=data.length;}
 }
 // AGW2 reference 46997457258: the actual heavy+C band's complete pre-art working set has 130 ranges.
 // The 96-range DEV_SCENE decoder belongs to a different format. Do not remove any original range.
 const originalCounts={'08da':40,b481:53,'736c':130};
 need(tokens.length===1&&base.chunks.length===originalCounts[tokens[0].key]&&chunks.length===base.chunks.length+2&&chunks.length<=132&&
      len*4<=8*1024*1024&&pages.length<=32,'retained AGW2 per-band closure and memory budget');
 const verts=new Float32Array(len);let off=0;for(const p of pieces){verts.set(p,off);off+=p.length;}
 return {...base,verts,chunks,atlas:{...base.atlas,pages},sourceHashes:chunks.map(c=>c.sourceHash)};
}
export function verifyFinishGPU(a){
 const all=a.batches.filter(b=>isRender(b.kind));
 for(const t of Object.values(PINS)){
  const present=a.batches.some(b=>b.sourceOverlaySha256===t.house);
  for(const [s,h] of [t.inside,t.outside].entries()){const found=all.filter(b=>b.sourceHash===h);need(found.length===Number(present)&&found.every(x=>x.count===t.faces[s]*3),'actual range inventory');}
 }
 need(all.every(b=>Object.values(PINS).some(t=>t.inside===b.sourceHash||t.outside===b.sourceHash)),'foreign GPU finish');
}
