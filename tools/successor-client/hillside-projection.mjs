// Project exactly three retained C1 neighbors, the replacement surface and source-authored structure.
import {CUT,LOWER,UPPER,HCL_CTX,HCL_WORLD} from './hillside-source.mjs';
import {PILOT_TERRAIN_BODY,exterior,expectedPilotGpu} from './render/successor-prism-render.mjs';
import {weatherPage} from './render/successor-agc2-weather.mjs';
const ORIGINAL='3ec1ada9ddba26a28d8d2799131fc21f4364e3386d9bb6ee0cf2ab254e6c01ae';
const PARCEL='dd6356429b38b57db5fbaf5bd021a20066ab4e176dfba966193bfaece46a0623';
const mats={'aged-bituminous-roof':3,'aged-painted-timber':5,'poured-concrete':1,'cast-concrete-bearing-beam':1,'dusty-recessed-glass':4,
'faded-kitchen-enamel':6,'grey-board-marked-concrete':2,'old-limewashed-partition':2,'weathered-steel-guard':4,'worn-linen-over-timber':5,'worn-white-enamel':6};
const surfaces={'natural-retained':1,'engineered-cut-wall':5,'engineered-bed':2};
const need=(v,m)=>{if(!v)throw Error(m);};
const coord=q=>{need(Array.isArray(q)&&q.length===2&&q.every(Number.isSafeInteger)&&q[1]>0,'Invalid exact rational cut coordinate');return q[0]/q[1];};
function xyz(p){const [x,z,y]=p.map(coord);return [x,y,z];}
const matching=(xs,p)=>xs.some(q=>p.every((x,i)=>Math.abs(x-q[i])<.012));
export function hillsideCatalog(input){
 return {domain:'DEV-PRISM-ENSEMBLE-v1',canonicalWorld:false,contextId:HCL_CTX,terrainWorldId:HCL_WORLD,planHashes:[],
  tileHashes:Object.fromEntries(input.tiles.filter(t=>t.key!=='-9,5').map(t=>[t.key,t.sourceHash])),rawHashes:[LOWER,UPPER].sort()};
}
export async function projectHillside(w,input,project){
 const [cut,lower,upper]=input.objects;
 need(cut.schema==='STRATA_A05_DEV_HILLSIDE_EXCAVATION_V1'&&lower.schema==='STRATA_A05_DEV_HILLSIDE_PODVAL_V1'&&
  upper.schema==='STRATA_A00_DEV_HILLSIDE_LIVING_FLOOR_V1'&&[cut,lower,upper].every(x=>x.parcel_id===PARCEL)&&
  cut.target_chunk.join(',')==='-9,5'&&cut.cut_bounds_xz_cm.join(',')==='-89700,50550,-88650,51950'&&upper.basement_raw_sha256===LOWER,
  'Wrong exact hillside source lineage');
 const tilePage=await weatherPage(PILOT_TERRAIN_BODY),atlas={...tilePage,worldId:HCL_WORLD,terrainWorldId:HCL_WORLD,
  scope:'terrain-v1',sourceHashes:[],provenanceSha256:PILOT_TERRAIN_BODY};
 // A02 decodes all four exact C1 inputs to verify seam geometry; only three enter output.
 const ground=await project(w,{worldId:HCL_WORLD,manifest:input.manifest,records:input.tiles,atlas});
 const pieces=[],chunks=[],verticesByChunk=new Map();
 let size=0;
 function push(data,c){chunks.push({...c,first:size/7,count:data.length/7,slot:chunks.length});size+=data.length;pieces.push(data);}
 for(const c of ground.chunks){
  need(c.kind===10&&c.count===600,'A02 C1 type-10 decode required');
  const v=ground.verts.slice(c.first*7,(c.first+c.count)*7), origin=c.origin.map(Number),points=[];
  for(let i=0;i<v.length;i+=7)points.push(v.slice(i,i+3).map((x,k)=>x*100+origin[k]));
  verticesByChunk.set(c.sourceHash,points);
  if(c.sourceHash!==ORIGINAL)push(v,c);
 }
 need(ground.chunks.length===4&&chunks.length===3&&verticesByChunk.has(ORIGINAL),'Original target must be excluded from GPU draws');
 const d=cut.geometry, signed=d.signed_original_chunk_edge_xzy,pts=d.positions_xzy_rational_cm.map(xyz);
 need(signed.length===40&&d.triangles_with_surface.length===272,'Exact signed edge and cut-face count required');
 for(const [a,b] of signed){
  const u=xyz(a),v=xyz(b);
  for(const p of [u,v]){
   need(matching(verticesByChunk.get(ORIGINAL),p)&&matching(pts,p),'Edited surface lost a signed original seam point');
  }
  const key=u[0]===-90000&&v[0]===-90000?'-10,5':u[0]===-80000&&v[0]===-80000?'-8,5':u[2]===50000&&v[2]===50000?'-9,4':null;
  if(key){const h=input.tiles.find(x=>x.key===key).sourceHash;need(matching(verticesByChunk.get(h),u)&&matching(verticesByChunk.get(h),v),'Neighbor was shifted or replaced');}
 }
 const origin=[-90000n,0n,50000n],mins=[Infinity,Infinity,Infinity],maxs=mins.map(()=>-Infinity),raw=[],counts={};
 for(const [i,j,k,tag] of d.triangles_with_surface){
  need(Object.hasOwn(surfaces,tag)&&pts[i]&&pts[j]&&pts[k],'Exact hillside surface type/indices');
  const triangle=[pts[i],pts[k],pts[j]],a=triangle[1].map((x,q)=>x-triangle[0][q]),b=triangle[2].map((x,q)=>x-triangle[0][q]),n=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],len=Math.hypot(...n);
  need(len>0,'Degenerate edited surface');
  for(const v of triangle){
   const p=v.map((x,q)=>(x-Number(origin[q]))/100);
   p.forEach((x,q)=>{mins[q]=Math.min(x,mins[q]);maxs[q]=Math.max(x,maxs[q])});
   raw.push(...p,...n.map(x=>x/len),surfaces[tag]);
  }
  counts[tag]=(counts[tag]??0)+1;
 }
 need(counts['natural-retained']===230&&counts['engineered-cut-wall']===28&&counts['engineered-bed']===14,'Exact HCL1 cut coverage required');
 push(new Float32Array(raw),{origin,min:mins,max:maxs,kind:'hillside-cut',sourceHash:CUT,near:true,materialPage:0});
 const pages=[];
 for(const [shape,h] of [[lower,LOWER],[upper,UPPER]]){
  const g=exterior(shape,{materialId:mats,maxFaces:4000}),p=await weatherPage(h,{purpose:'housing',source_epoch:shape.source_epoch});
  pages.push(p);
  push(g.data,{origin:g.origin,min:g.min,max:g.max,kind:'successor-exterior',sourceHash:h,parcel:PARCEL,
   domain:'DEV-PRISM-ENSEMBLE-v1',near:true,materialPage:pages.length});
 }
 need(lower.raw_development_collision_solids.length+upper.raw_development_collision_solids.length===94,'HCL1 architecture collision authority absent');
 const verts=new Float32Array(size);let at=0;for(const p of pieces){verts.set(p,at);at+=p.length}
 return {verts,chunks,atlas:{...ground.atlas,pages},manifest:{...ground.manifest,terrainWorldId:HCL_WORLD,worldId:HCL_CTX,contextId:HCL_CTX,
  domain:'DEV-PRISM-ENSEMBLE-v1',canonicalWorld:false,weatherArt:true},sourceHashes:[...chunks.map(x=>x.sourceHash)]};
}
export const expectedHillsideGpu=expectedPilotGpu;
