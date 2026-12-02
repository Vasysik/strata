import {POND_WORLD,POND_CONTEXT} from './west-pond-source.mjs';
import {PILOT_TERRAIN_BODY,expectedPilotGpu} from './render/successor-prism-render.mjs';
import {weatherPage} from './render/successor-agc2-weather.mjs';
import {sha} from './successor-agc2-source.mjs';
const need=(v,m)=>{if(!v)throw Error(m)};
const DOMAIN='DEV-PRISM-ENSEMBLE-v1';
const divide=(n,d)=>{
 need(typeof n==='string'&&/^-?[0-9]{1,14}$/.test(n)&&Number.isSafeInteger(d)&&d>0&&d<=100000,'Bad exact original water vertex');
 return Number(n)/d;
};
export function pondCatalog(input){
 return {domain:DOMAIN,canonicalWorld:false,contextId:POND_CONTEXT,terrainWorldId:POND_WORLD,planHashes:[],
   tileHashes:Object.fromEntries(input.tiles.map(t=>[t.key,t.sourceHash])),rawHashes:[]};
}
async function pondPage(){
 const albedo=new Uint8Array(408*204*4),roughness=new Uint8Array(408*204);
 for(let x=0;x<408;x++)for(let y=0;y<204;y++){
  const u=Math.min(63,Math.max(0,x%68-2)),v=Math.min(63,Math.max(0,y%68-2));
  const f=Math.round(7*Math.sin((u-v)*Math.PI/32)+4*Math.sin((u+2*v)*Math.PI/16)),i=y*408+x;
  albedo.set([52+f,108+f,137+f,255],i*4);roughness[i]=119;
 }
 return {albedo,roughness,row:2,albedoSha256:await sha(albedo),roughnessSha256:await sha(roughness)};
}
function vertexBuffer(vertices,indices){
 const data=[],min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 for(const [ia,ib,ic] of indices){
  const a=vertices[ia],b=vertices[ib],c=vertices[ic];need(a&&b&&c,'Actual exact source surface indices');
  const u=b.map((q,i)=>q-a[i]),v=c.map((q,i)=>q-a[i]),n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],len=Math.hypot(...n);
  need(len>0,'Actual source plot produced a degenerate triangle');
  const normal=n.map(q=>q*(n[1]>0?1:-1)/len);
  for(const p of n[1]>0?[a,b,c]:[a,c,b]){
   p.forEach((v,i)=>{min[i]=Math.min(v,min[i]);max[i]=Math.max(v,max[i])});
   data.push(...p,...normal,1);
  }
 }
 return {data:new Float32Array(data),min,max};
}
export async function projectPond(w,raw,project){
 const {pond}=raw,landPage=await weatherPage(PILOT_TERRAIN_BODY),water=await pondPage();
 const base=await project(w,{worldId:POND_WORLD,manifest:raw.manifest,records:raw.tiles,atlas:{...landPage,worldId:POND_WORLD,terrainWorldId:POND_WORLD,scope:'terrain-v1',sourceHashes:[],provenanceSha256:PILOT_TERRAIN_BODY}});
 need(base.chunks.length===2&&base.chunks.every(c=>c.kind===10&&c.count===600),'Two exact untouched original dry C1 meshes required');
 const dry=new Map();
 for(const c of base.chunks){
  const world=c.origin.map(Number),edge=new Map(),v=base.verts.subarray(c.first*7,(c.first+c.count)*7);
  for(let i=0;i<v.length;i+=7)if(v[i+2]===0)edge.set(Math.round(v[i]*100/1000),v[i+1]*100+world[1]);
  dry.set(c.sourceHash,edge);
 }
 const declared=new Map(),chunks=[...base.chunks],parts=[base.verts];let n=base.verts.length,standing=0;
 const add=(geom,kind,sourceHash,origin,materialPage)=>{
  chunks.push({kind,sourceHash,origin,min:geom.min,max:geom.max,materialPage,near:true,first:n/7,count:geom.data.length/7,slot:chunks.length});
  n+=geom.data.length;parts.push(geom.data);
 };
 for(const [j,c] of pond.mixed_chunks.entries()){
  const x=-10+Math.floor(j/4),z=j%4,key=x+','+z,ox=x*10000,oz=z*10000;
  const h=c.surface_y_cm_row_major;
  need(c.chunk_xz.join(',')===key&&h.length===121&&h.every(Number.isSafeInteger)&&!declared.has(key),'Wrong mixed terrain roster');
  const v=h.map((cm,i)=>[i%11*10,cm/100,Math.floor(i/11)*10]),t=[];
  for(let z=0;z<10;z++)for(let x=0;x<10;x++){
   const nw=11*z+x,ne=nw+1,sw=nw+11,se=sw+1;
   t.push([nw,sw,ne],[ne,sw,se]); // original NE–SW terrain diagonal
  }
  declared.set(key,h);
  if(z===3){
   const s=pond.dry_seam_witnesses.find(q=>q.mixed_chunk_xz.join(',')===key),edge=dry.get(s.original_dry_C1_record_hash);
   need(edge.size===11&&s.exact_shared_heights_cm.every((y,i)=>y===h[110+i]&&Math.abs(y-edge.get(i))<.006),'Dry→mixed mesh seam lost original C1 equality');
  }
  const origin=[BigInt(ox),0n,BigInt(oz)];add(vertexBuffer(v,t),'pond-natural',c.content_sha256,origin,0);
  const a=c.water;
  need(a.chunk_xz.join(',')===key&&a.collision_admitted===false&&a.channel_surface_generated===false&&a.owned_channel_centerlines_xzy_width_flow_kind_flags.length===0,
   'No fabricated channels, river or water collision');
  const p=a.standing_water_vertices_rational_cm.map(([x,z,d,y])=>{
   const m=[(divide(x,d)-ox)/100,y/100,(divide(z,d)-oz)/100];
   need(y===75598&&m[0]>=0&&m[0]<=100&&m[2]>=0&&m[2]<=100,'Only original standing water tile and surface');
   return m;
  });
  need(a.standing_water_triangles.every(row=>row.length===4&&row[3]===4),'Wrong original standing water kind');
  standing+=a.standing_water_triangles.length;
  add(vertexBuffer(p,a.standing_water_triangles),'pond-water',a.content_sha256,origin,1);
 }
 for(const [key,h] of declared){
  const [x,z]=key.split(',').map(Number),south=declared.get(x+','+(z+1)),east=declared.get((x+1)+','+z);
  if(south)need(h.slice(110,121).every((v,i)=>v===south[i]),'Mixed Z seam moved');
  if(east)need(h.filter((_,j)=>j%11===10).every((v,i)=>v===east[i*11]),'Mixed X seam moved');
 }
 need(declared.size===8&&standing===21,'Original 8 mixed tiles and 21 render-only standing triangles');
 const verts=new Float32Array(n);let at=0;for(const b of parts){verts.set(b,at);at+=b.length;}
 return {verts,chunks,atlas:{...base.atlas,pages:[water]},manifest:{...base.manifest,terrainWorldId:POND_WORLD,worldId:POND_CONTEXT,contextId:POND_CONTEXT,domain:DOMAIN,canonicalWorld:false,weatherArt:true},sourceHashes:chunks.map(c=>c.sourceHash)};
}
export const expectedPondGpu=expectedPilotGpu;
export function verifyPondGpu(a,e,c){
 const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
 need(a.backend==='WebGL2'&&Object.keys(e).every(k=>same(a[k],e[k]))&&same(a.sourceCatalog,c)&&same(a.nearSourceCatalog,c)&&
   a.batches.filter(b=>b.kind==='pond-water').reduce((n,b)=>n+b.count,0)===63&&
   a.batches.filter(b=>b.kind==='pond-natural').reduce((n,b)=>n+b.count,0)===4800,'Actual A02 pond source meshes/GPU readback mismatch');
}
