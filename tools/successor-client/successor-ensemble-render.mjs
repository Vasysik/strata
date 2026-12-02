// Source-bound visual meshes for the separately admitted AGC3 DEV window.
import {verifyEnsembleWindow} from '../successor-ensemble-source.mjs';
import {PILOT_CONTEXT,PILOT_WORLD,PILOT_TERRAIN_BODY,exterior,expectedPilotGpu} from './successor-prism-render.mjs';
import {stageStreet,STREET_SHA} from './successor-ensemble-street.mjs';
import {weatherPage} from './successor-agc2-weather.mjs';
export const ENSEMBLE_RENDER='DEV-PRISM-ENSEMBLE-v1';
const materialIds=Object.freeze({
 'concrete-plinth':1,'poured-concrete':1,'weathered-access-concrete':1,
 'weathered-panel':2,'pale-weathered-concrete':2,'aged-split-panel':2,
 'flat-dark-roof':3,'aged-dark-roof':3,'roof-fascia':3,
 'workshop-roof-monitor':4,
 'stained-concrete':5,'stained-cast-concrete':5,'dark-retaining-concrete':5,
 'chamfered-concrete-cornice':6
});
const need=(v,m)=>{if(!v)throw Error(m);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
export function ensembleCatalog({tiles,buildings}){
 return {domain:ENSEMBLE_RENDER,canonicalWorld:false,contextId:PILOT_CONTEXT,terrainWorldId:PILOT_WORLD,planHashes:[],
  tileHashes:Object.fromEntries(tiles.map(t=>[t.key,t.sourceHash])),rawHashes:buildings.map(p=>p.sourceHash).sort()};
}
export async function projectEnsemble(w,spec,projectTerrain){
 const {input,pins,streetBytes}=spec.successorEnsemble;
 const {manifest,tiles,buildings}=await verifyEnsembleWindow(input,pins);
 const atlas={...await weatherPage(PILOT_TERRAIN_BODY),worldId:PILOT_WORLD,terrainWorldId:PILOT_WORLD,scope:'terrain-v1',
  sourceHashes:[],provenanceSha256:PILOT_TERRAIN_BODY};
 const ground=await projectTerrain(w,{worldId:PILOT_WORLD,manifest,records:tiles,atlas});
 need(ground.chunks.length===tiles.length&&ground.chunks.every(c=>c.kind===10&&c.count===600),'AGC3 original C1 Rust terrain projection');
 const pieces=[ground.verts],ranges=ground.chunks.slice(),pages=[];
 let size=ground.verts.length;
 for(const {parcel,sourceHash,model,visual,type} of buildings){
  // Civic uses unaltered top-level geometry; its material era comes only from the pinned sidecar.
  const mesh=exterior(model,{materialId:materialIds,maxFaces:8192});
  const {data,origin,min,max}=mesh;
  pages.push(await weatherPage(sourceHash,visual));
  ranges.push({slot:ranges.length,first:size/7,count:data.length/7,origin,min,max,kind:'successor-exterior',
   sourceHash,parcel,near:true,materialPage:pages.length,domain:ENSEMBLE_RENDER,type});
  pieces.push(data);size+=data.length;
 }
 if(streetBytes){
  const groups=await stageStreet(streetBytes,ground,tiles);
  for(const {tile,data,origin} of groups){
   const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
   for(let i=0;i<data.length;i+=7)for(let j=0;j<3;j++){
    min[j]=Math.min(min[j],data[i+j]);max[j]=Math.max(max[j],data[i+j]);
   }
   ranges.push({slot:ranges.length,first:size/7,count:data.length/7,origin,min,max,kind:'road',
    sourceHash:STREET_SHA,terrainHash:tile.sourceHash,materialPage:0,near:true,domain:'DEV-PRISM-ENSEMBLE-STREET-v1'});
   pieces.push(data);size+=data.length;
  }
 }
 need(pages.length===buildings.length&&pages.length<=32&&size*4<=8*1024*1024,'AGC3 bounded GPU working set');
 const verts=new Float32Array(size);let off=0;
 for(const p of pieces){verts.set(p,off);off+=p.length;}
 return {manifest:{...ground.manifest,worldId:PILOT_CONTEXT,contextId:PILOT_CONTEXT,terrainWorldId:PILOT_WORLD,
  domain:ENSEMBLE_RENDER,canonicalWorld:false,weatherArt:true},verts,chunks:ranges,atlas:{...ground.atlas,pages},
  sourceHashes:[...tiles.map(p=>p.sourceHash),...buildings.map(p=>p.sourceHash)]};
}
export function verifyEnsembleGpuAudit(a,expected,catalog){
 need(a?.backend==='WebGL2'&&a.domain===ENSEMBLE_RENDER&&a.contextId===PILOT_CONTEXT&&
  a.terrainWorldId===PILOT_WORLD&&a.canonicalWorld===false,'Actual AGC3 GPU readback missing');
 for(const k of Object.keys(expected))need(same(a[k],expected[k]),'AGC3 GPU bytes differ: '+k);
 need(same(a.sourceCatalog,catalog)&&same(a.nearSourceCatalog,catalog),'AGC3 GPU/physics source inventory mismatch');
}
export async function expectedEnsembleGpu(projection){
 const base=await expectedPilotGpu(projection);
 for(const [i,c] of projection.chunks.entries())if(c.kind==='road'){
  Object.assign(base.batches[i],{domain:c.domain,terrainHash:c.terrainHash,materialPage:0});
 }
 for(const [i,c] of projection.chunks.entries())if(c.kind.startsWith?.('successor-interior'))Object.assign(base.batches[i],{doorId:c.doorId,doorState:c.doorState,interiorRevision:c.interiorRevision,stageId:c.stageId,sourceOverlaySha256:c.sourceOverlaySha256,materialPage:c.materialPage});
 return base;
}
