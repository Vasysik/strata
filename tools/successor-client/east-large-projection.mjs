import {WIDE, WORLD, CTX,need,hashState} from './east-large-source.mjs';
import {PILOT_TERRAIN_BODY} from './render/successor-prism-render.mjs';
import {weatherPage} from './render/successor-agc2-weather.mjs';
import {authoredInteriorPage} from './interior-materials.mjs';
import {expectedEnsembleGpu,verifyEnsembleGpuAudit} from './render/successor-ensemble-render.mjs';
const domain='DEV-PRISM-ENSEMBLE-v1';
const materials={'single-section-grey-concrete':1,'section-paint-chipped-timber':5,'section-matte-enamel':6,'section-weather-seam':3,'section-weathered-entrance-leaf':5};
export const catalog=input=>({domain,canonicalWorld:false,contextId:CTX,terrainWorldId:WORLD,planHashes:[],tileHashes:{'5,3':input.tile.sourceHash},rawHashes:[WIDE]});
export function projectPrisms(s){
 const vertices=s.positions_xzy_cm,faces=s.triangles_with_material,solids=s.raw_development_collision_solids;
 need(vertices.length===8*solids.length&&faces.length===12*solids.length&&solids.length<=600,'ELV2 one exact mesh per source prism');
 const pos=[];
 for(const [k,b] of solids.entries()){
  const corners=b.corners_xz_numerator_cm,den=b.xz_denominator;
  need([1,1e6].includes(den)&&corners.length===4&&b.y_range_cm.length===2,'ELV2 exact rational corners');
  for(let j=0;j<8;j++){
   const [x,z]=corners[j%4],y=b.y_range_cm[j>>2],p=[x/den,z/den,y];
   need([x,z,y].every(Number.isSafeInteger)&&vertices[k*8+j].every((v,i)=>Number.isSafeInteger(v)&&Math.abs(v-p[i])<=.5000001),'ELV2 visual vertices differ from physical geometry');
   pos.push([(p[0]-50000)/100,p[2]/100,(p[1]-30000)/100]);
  }
 }
 const data=[],min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 for(const [i,[a,b,c,tag]] of faces.entries()){
  const lo=Math.floor(i/12)*8;
  need([a,b,c].every(j=>Number.isInteger(j)&&j>=lo&&j<lo+8)&&Object.hasOwn(materials,tag),'ELV2 face references exact source prism and known material');
  const p=[pos[a],pos[b],pos[c]],u=p[1].map((v,k)=>v-p[0][k]),v=p[2].map((v,k)=>v-p[0][k]);
  const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],norm=Math.hypot(...n);
  need(norm>1e-8,'ELV2 nondegenerate original triangle');
  for(const q of p){q.forEach((v,k)=>{min[k]=Math.min(v,min[k]);max[k]=Math.max(v,max[k])});data.push(...q,...n.map(x=>x/norm),materials[tag]);}
 }
 return {verts:Float32Array.from(data),origin:[50000n,0n,30000n],min,max};
}
export async function projectEast(w,{input,generation},project){
 const tilePage=await weatherPage(PILOT_TERRAIN_BODY);
 const atlas={...tilePage,worldId:WORLD,terrainWorldId:WORLD,scope:'terrain-v1',sourceHashes:[],provenanceSha256:PILOT_TERRAIN_BODY};
 const ground=await project(w,{worldId:WORLD,manifest:input.manifest,records:[input.tile],atlas});
 need(ground.chunks.length===1&&ground.chunks[0].kind===10&&ground.chunks[0].count===600,'ELV2 actual unchanged east terrain');
 const chunks=[...ground.chunks],parts=[ground.verts];let n=ground.verts.length;
 const meta={interiorRevision:generation,stageId:WIDE,sourceOverlaySha256:WIDE,materialPage:1};
 const add=(solid,kind,sourceHash,doorId=null,doorState=null)=>{
  const {verts,...g}=projectPrisms(solid);
  chunks.push({kind,sourceHash,doorId,doorState,...meta,...(kind==='successor-exterior'?{domain,parcel:input.p.original_parcel_id}:{}),...g,near:true,first:n/7,count:verts.length/7,slot:chunks.length});
  n+=verts.length;parts.push(verts);
 };
 for(const [i,s] of input.p.sections.entries()){
  add(s,'successor-interior-static',WIDE);
  for(const d of s.doors){
   const state=d.name==='exterior'&&input.variant===i+1?'closed':'open',p=d.state_payloads[state];
   need(p.raw_development_collision_solids.length===1,'ELV2 exact selected collision leaf');
   add(p,'successor-interior-leaf',await hashState(p),d.door_id,state);
  }
 }
 // Exact A05 weather-closing joint is exterior geometry from this same two-section packet.
 add(input.p.joint_geometry,'successor-exterior',WIDE);
 const verts=new Float32Array(n);let j=0;for(const a of parts){verts.set(a,j);j+=a.length;}
 return {verts,chunks,atlas:{...ground.atlas,pages:[await authoredInteriorPage(WIDE)]},manifest:{...ground.manifest,worldId:CTX,contextId:CTX,terrainWorldId:WORLD,domain,canonicalWorld:false,weatherArt:true},sourceHashes:chunks.map(c=>c.sourceHash)};
}
export const expected=expectedEnsembleGpu;
export function verify(a,e,c,input){
 verifyEnsembleGpuAudit(a,e,c);
 const leaves=a.batches.filter(x=>x.kind==='successor-interior-leaf');
 const statics=a.batches.filter(x=>x.kind==='successor-interior-static');
 const exterior=a.batches.filter(x=>x.kind==='successor-exterior');
 need(leaves.length===142&&statics.length===2&&exterior.length===1&&exterior[0].parcel===input.p.original_parcel_id&&(leaves.concat(statics,exterior).reduce((n,x)=>n+x.count,0)===1307*36),'ELV2 1307 source-paired real displayed prisms');
 for(const [i,s] of input.p.sections.entries())need(leaves.find(l=>l.doorId===s.doors[0].door_id)?.doorState===(input.variant===i+1?'closed':'open'),'ELV2 shown outside leaf must match physical selection');
}
