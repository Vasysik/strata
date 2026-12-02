import {BASE,HOUSE,HEN_CTX,HEN_WORLD,HEN_PARCEL,OUTSIDE_LEAF} from './historic-entry-source.mjs';
import {PILOT_TERRAIN_BODY,exterior} from './render/successor-prism-render.mjs';
import {expectedEnsembleGpu,verifyEnsembleGpuAudit} from './render/successor-ensemble-render.mjs';
import {weatherPage} from './render/successor-agc2-weather.mjs';
import {authoredInteriorPage} from './interior-materials.mjs';
import {sha} from './successor-agc2-source.mjs';
const DOMAIN='DEV-PRISM-ENSEMBLE-v1';
const need=(v,m)=>{if(!v)throw Error(m)};
const outside={'weathered-panel':2,'flat-dark-roof':3,'roof-fascia':4,'concrete-plinth':1};
const inside={'poured-concrete':1,'matte-enamel-fixture':6,'weathered-entrance-timber':5,'aged-painted-timber':5,'pale-weathered-concrete':2,'stained-concrete':3};
function encoded(p){
 const ordered=o=>Array.isArray(o)?o.map(ordered):(o!==null&&typeof o==='object'?Object.fromEntries(Object.keys(o).sort().map(k=>[k,ordered(o[k])])):o);
 return new TextEncoder().encode(JSON.stringify(ordered(p)));
}
export function historicCatalog(input){
 return {domain:DOMAIN,canonicalWorld:false,contextId:HEN_CTX,terrainWorldId:HEN_WORLD,planHashes:[],
  tileHashes:Object.fromEntries(input.tiles.map(t=>[t.key,t.sourceHash])),rawHashes:[BASE]};
}
// A05's original nearest-cm display mesh is independently checked against each exact
// solid, then actual GPU positions use the same rational corners A07 contacts.
export function exactPrisms(s){
 const m=s.positions_xzy_cm,faces=s.triangles_with_material,solids=s.raw_development_collision_solids;
 need(m.length===8*solids.length&&faces.length===12*solids.length&&solids.length<=112,'HEN2 rendered prism roster');
 const pos=[];
 for(const [k,x] of solids.entries()){
  const corners=x.corners_xz_numerator_cm;
  need(x.xz_denominator===1e6&&Array.isArray(corners)&&corners.length===4&&x.y_range_cm.length===2,'HEN2 rational prism handoff');
  for(let j=0;j<8;j++){
   const t=[...corners[j%4].map(q=>q/1e6),x.y_range_cm[j>>2]];
   const index=8*k+j;
   need(m[index].every((v,i)=>Number.isSafeInteger(v)&&Math.abs(v-t[i])<=.5000001),'HEN2 producer mesh differs from exact prism');
   pos.push(t);
  }
 }
 const ox=Math.floor(Math.min(...pos.map(p=>p[0]))/10000)*10000,oz=Math.floor(Math.min(...pos.map(p=>p[1]))/10000)*10000;
 const xyz=pos.map(([x,z,y])=>[(x-ox)/100,y/100,(z-oz)/100]),data=[],min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 for(const [i,f] of faces.entries()){
  const [a,b,c,tag]=f,lo=Math.floor(i/12)*8;
  need([a,b,c].every(j=>Number.isSafeInteger(j)&&j>=lo&&j<lo+8)&&Object.hasOwn(inside,tag),'HEN2 visual/material source face');
  const p=[xyz[a],xyz[b],xyz[c]],u=p[1].map((v,k)=>v-p[0][k]),v=p[2].map((v,k)=>v-p[0][k]),n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],len=Math.hypot(...n);
  need(len>1e-8,'HEN2 degenerate displayed prism');
  for(const point of p){point.forEach((v,k)=>{min[k]=Math.min(v,min[k]);max[k]=Math.max(v,max[k])});data.push(...point,...n.map(q=>q/len),inside[tag]);}
 }
 return {data:new Float32Array(data),origin:[BigInt(ox),0n,BigInt(oz)],min,max};
}
export async function projectHistoric(w,{input,generation},project){
 const {base,house,variant}=input;
 const tilePage=await weatherPage(PILOT_TERRAIN_BODY),atlas={...tilePage,worldId:HEN_WORLD,terrainWorldId:HEN_WORLD,scope:'terrain-v1',sourceHashes:[],provenanceSha256:PILOT_TERRAIN_BODY};
 const ground=await project(w,{worldId:HEN_WORLD,manifest:input.manifest,records:input.tiles,atlas});
 need(ground.chunks.length===2&&ground.chunks.every(c=>c.kind===10&&c.count===600),'HEN2 needs original untouched C1 render surfaces');
 const chunks=[...ground.chunks],parts=[ground.verts];let n=ground.verts.length;
 const pages=await Promise.all([weatherPage(BASE,{purpose:'housing',source_epoch:house.source_epoch}),authoredInteriorPage(HOUSE)]);
 function add(m,c){
  chunks.push({...c,first:n/7,count:m.data.length/7,slot:chunks.length,origin:m.origin,min:m.min,max:m.max,near:true});
  parts.push(m.data);n+=m.data.length;
 }
 add(exterior(base,{materialId:outside}),{kind:'successor-exterior',sourceHash:BASE,parcel:HEN_PARCEL,domain:DOMAIN,materialPage:1});
 const meta={interiorRevision:generation,stageId:HOUSE,sourceOverlaySha256:HOUSE,materialPage:2};
 add(exactPrisms(house),{kind:'successor-interior-static',sourceHash:HOUSE,doorId:null,doorState:null,...meta});
 for(const d of house.doors){
  const state=d.door_id===OUTSIDE_LEAF&&variant===2?'closed':'open',p=d.state_payloads[state];
  need(p.raw_development_collision_solids.length===1,'HEN2 missing unique full leaf collision-to-visual');
  add(exactPrisms(p),{kind:'successor-interior-leaf',sourceHash:await sha(encoded(p)),doorId:d.door_id,doorState:state,...meta});
 }
 const verts=new Float32Array(n);let i=0;for(const a of parts){verts.set(a,i);i+=a.length;}
 return {verts,chunks,atlas:{...ground.atlas,pages},manifest:{...ground.manifest,terrainWorldId:HEN_WORLD,worldId:HEN_CTX,contextId:HEN_CTX,
  domain:DOMAIN,canonicalWorld:false,weatherArt:true},sourceHashes:chunks.map(x=>x.sourceHash)};
}
export const expectedHistoricGpu=expectedEnsembleGpu;
export function verifyHistoricGpu(a,e,c,variant){
 verifyEnsembleGpuAudit(a,e,c);
 const projected=a.batches.filter(b=>b.kind==='successor-interior-leaf');
 need(projected.length===16&&projected.every(b=>b.sourceOverlaySha256===HOUSE)&&projected.find(b=>b.doorId===OUTSIDE_LEAF)?.doorState===(variant===2?'closed':'open'),
 'HEN2 exact staged leaf not in real A02 audit');
}
