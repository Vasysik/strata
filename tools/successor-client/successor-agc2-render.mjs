// Actual A02 projection for source-pinned AGC2 near windows.
import {verifyClusterWindow} from '../successor-agc2-source.mjs';
import {PILOT_CONTEXT,PILOT_WORLD,PILOT_TERRAIN_BODY,exterior,materialPage,expectedPilotGpu} from './successor-prism-render.mjs';
import {weatherPage} from './successor-agc2-weather.mjs';
export const AGC2_RENDER='DEV-PRISM-CLUSTER-v2';
const need=(v,m)=>{if(!v)throw Error(m);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);

export function clusterCatalog({tiles,buildings}){
 return {domain:AGC2_RENDER,canonicalWorld:false,contextId:PILOT_CONTEXT,terrainWorldId:PILOT_WORLD,planHashes:[],
  tileHashes:Object.fromEntries(tiles.map(t=>[t.key,t.sourceHash])),rawHashes:buildings.map(p=>p.sourceHash).sort()};
}
export async function projectClusterPrism(w,spec,projectTerrain){
 const {manifest,tiles,buildings}=await verifyClusterWindow(spec.successorCluster);
 const weather=!(typeof location!=='undefined'&&new URLSearchParams(location.search).get('qa')==='1'&&new URLSearchParams(location.search).get('weather')==='baseline');
 const base=await (weather?weatherPage(PILOT_TERRAIN_BODY):materialPage(PILOT_TERRAIN_BODY));
 const terrainAtlas={...base,worldId:PILOT_WORLD,terrainWorldId:PILOT_WORLD,scope:'terrain-v1',
  sourceHashes:[],provenanceSha256:PILOT_TERRAIN_BODY};
 const ground=await projectTerrain(w,{worldId:PILOT_WORLD,manifest,records:tiles,atlas:terrainAtlas});
 need(ground.chunks.length===4&&ground.chunks.every(c=>c.kind===10&&c.count===600),'AGC2 original C1 Rust terrain projection');
 const pieces=[ground.verts],ranges=ground.chunks.slice(),pages=[];
 let size=ground.verts.length;
 for(const {parcel,sourceHash,model} of buildings){
  const {data,origin,min,max}=exterior(model);
  pages.push(await (weather?weatherPage(sourceHash,model.decision):materialPage(sourceHash)));
  ranges.push({slot:ranges.length,first:size/7,count:data.length/7,origin,min,max,kind:'successor-exterior',
   sourceHash,parcel,near:true,materialPage:pages.length,domain:AGC2_RENDER});
  pieces.push(data);size+=data.length;
 }
 need(pages.length<=23&&size*4<=8*1024*1024,'AGC2 bounded GPU working set');
 const verts=new Float32Array(size);let off=0;
 for(const p of pieces){verts.set(p,off);off+=p.length;}
 return {manifest:{...ground.manifest,worldId:PILOT_CONTEXT,contextId:PILOT_CONTEXT,terrainWorldId:PILOT_WORLD,
  domain:AGC2_RENDER,canonicalWorld:false,weatherArt:weather},verts,chunks:ranges,atlas:{...ground.atlas,pages},
  sourceHashes:[...tiles.map(p=>p.sourceHash),...buildings.map(p=>p.sourceHash)]};
}
export function verifyClusterGpuAudit(a,expected,catalog){
 need(a?.backend==='WebGL2'&&a.domain===AGC2_RENDER&&a.contextId===PILOT_CONTEXT&&
  a.terrainWorldId===PILOT_WORLD&&a.canonicalWorld===false,'Actual AGC2 WebGL2 audit missing');
 for(const k of Object.keys(expected))need(same(a[k],expected[k]),'AGC2 GPU readback differs: '+k);
 need(same(a.sourceCatalog,catalog)&&same(a.nearSourceCatalog,catalog),'AGC2 GPU/physics source inventory mismatch');
}
export const expectedClusterGpu=expectedPilotGpu;
