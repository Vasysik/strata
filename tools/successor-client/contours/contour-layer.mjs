// Optional proof-only opaque section: genuine 08da aperture and slab geometry; no glass or A07 data.
import {exactRead} from './successor-agc2-source.mjs';
import {authoredInteriorPage} from './interior-materials.mjs';
export const CONTOUR='48c3df1672971ab26e6b450452985ed78a689c4782f3a793e38f5af3b2fdd906',HISTORIC='319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32',BASE='0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb';
const mat={'08da-cream-chipped-window-sash':5,'08da-low-band-ochre-oilwash':4,'08da-offwhite-limewash':2,'08da-painted-timber-sash':5,'08da-pale-worn-plaster':2,'08da-plaster-ceiling-join':2,'08da-plaster-ceiling-soffit':2,'08da-plaster-window-head':2,'08da-plaster-window-jamb':2,'08da-stone-window-sill':3,'08da-worn-terrazzo-ground-surface':6};
const need=(v,s)=>{if(!v)throw Error(s)};
export async function openContour(url,fetchAsset){
 const flag=url.searchParams.get('contourProof');
 if(flag===null)return null;
 need(flag==='1'&&url.searchParams.get('qa')==='1','Interior contour visibility only in actual proof mode');
 const bytes=await exactRead(new URL('./successor-input/08da-interior-contour.json',url),288053,CONTOUR,{fetchAsset});
 const s=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
 need(bytes.length===288053&&s.schema==='STRATA_A05_DEV_08DA_INTERIOR_CONTOURS_V1'&&s.denominator_xz===1e6&&s.base_raw_sha256===BASE&&s.house_raw_sha256===HISTORIC&&
  s.verified_ground_top_plane_cm===76785&&s.top_partition_visual_caps===18&&s.measured_window_spans.length===29&&s.route_collision_unchanged&&s.raw_development_collision_solids.length===0&&s.raw_door_leaf_or_stair_mesh_replacement===false&&s.physically_admitted_glazing===false,
  'Exact source house contour scope mismatch');
 const {vertices_xzy_mixed_cm:v,triangles_with_material:f}=s.opaque;
 need(v.length===4940&&f.length===2470,'Exact contour mesh packet expected');
 const origin=[-100000n,0n,50000n],min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 const p=v.map(x=>{
  need(x.length===3&&x.every(Number.isSafeInteger)&&x[0]>-100100e6&&x[0]<-98200e6&&x[1]>=50600e6&&x[1]<=51900e6&&x[2]>=76785&&x[2]<=77625,'Outline extends beyond pinned standing shell');
  return [(x[0]/1e6+100000)/100,x[2]/100,(x[1]/1e6-50000)/100];
 });
 const verts=[];
 for(const [ia,ib,ic,m] of f){const [a,b,c]=[p[ia],p[ib],p[ic]];
  need(a&&b&&c&&Object.hasOwn(mat,m),'Invalid retained material/triangle');
  const x=b.map((e,i)=>e-a[i]),y=c.map((e,i)=>e-a[i]),n=[x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0]],l=Math.hypot(...n);
  need(l>1e-9,'Degenerate contour source triangle');
  for(const x of [a,b,c]){x.forEach((e,i)=>{min[i]=Math.min(e,min[i]);max[i]=Math.max(e,max[i]);});verts.push(...x,...n.map(e=>e/l),mat[m]);}
 }
 return {verts:Float32Array.from(verts),origin,min,max};
}
export async function appendContour(base,c){
 if(!c)return base;
 need(base.chunks.some(c=>c.kind==='successor-exterior'&&c.sourceHash===BASE)&&base.chunks.some(c=>c.kind==='successor-interior-static'&&c.sourceHash===HISTORIC),'No same exact live 08da house for contour');
 const verts=new Float32Array(base.verts.length+c.verts.length);verts.set(base.verts);verts.set(c.verts,base.verts.length);
 const pages=[...base.atlas.pages,await authoredInteriorPage(CONTOUR)];
 const {origin,min,max}=c;
 return {...base,verts,chunks:[...base.chunks,{kind:'08da-interior-contour',sourceHash:CONTOUR,first:base.verts.length/7,count:c.verts.length/7,slot:base.chunks.length,origin,min,max,near:true,materialPage:pages.length}],
  atlas:{...base.atlas,pages},sourceHashes:[...base.sourceHashes,CONTOUR]};
}
