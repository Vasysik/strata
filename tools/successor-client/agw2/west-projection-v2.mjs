import {projectFixedHouse,verifyFixedGPU} from './west-fixed-houses.mjs';
import {PILOT_CONTEXT,PILOT_WORLD,PILOT_TERRAIN_BODY,exterior} from './render/successor-prism-render.mjs';
import {expectedEnsembleGpu,verifyEnsembleGpuAudit} from './render/successor-ensemble-render.mjs';
import {weatherPage} from './render/successor-agc2-weather.mjs';
import {sha} from './successor-agc2-source.mjs';
import {projectHillside} from './hillside-projection.mjs';
import {exactPrisms} from './historic-entry-projection.mjs';
import {authoredInteriorPage} from './interior-materials.mjs';
import {projectInterior} from './agc4-interior-layer.mjs';
import {HISTORIC,HISTORIC_RAW,LOWER,UPPER,HOST_ORIGINAL,CUT} from './west-source-v2.mjs';
const DOMAIN='DEV-PRISM-ENSEMBLE-v1',FRONT='b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675';
const HCL_TILES=new Set(['-10,5','-9,4','-9,5','-8,5']);
const NEED=(v,m)=>{if(!v)throw Error(m)};
const materialIds={'concrete-plinth':1,'poured-concrete':1,'weathered-access-concrete':1,'weathered-panel':2,
 'pale-weathered-concrete':2,'aged-split-panel':2,'flat-dark-roof':3,'aged-dark-roof':3,'roof-fascia':3,
 'workshop-roof-monitor':4,'stained-concrete':5,'stained-cast-concrete':5,'dark-retaining-concrete':5,'chamfered-concrete-cornice':6};
function serialized(p){
 const ordered=o=>Array.isArray(o)?o.map(ordered):(o!==null&&typeof o==='object'?Object.fromEntries(Object.keys(o).sort().map(k=>[k,ordered(o[k])])):o);
 return new TextEncoder().encode(JSON.stringify(ordered(p)));
}
export function westCatalog(input){
 const lots=input.buildings.map(p=>p.sourceHash);
 if(input.edited)lots.push(LOWER,UPPER);
 return {domain:DOMAIN,canonicalWorld:false,contextId:PILOT_CONTEXT,terrainWorldId:PILOT_WORLD,planHashes:[],
   tileHashes:Object.fromEntries(input.tiles.filter(t=>!(input.edited&&t.sourceHash===HOST_ORIGINAL)).map(t=>[t.key,t.sourceHash])),
   rawHashes:lots.sort()};
}
export async function projectWestUnified(w,{input,states,generation,heavyToken,streets},project){
 const land=await weatherPage(PILOT_TERRAIN_BODY),atlas={...land,worldId:PILOT_WORLD,terrainWorldId:PILOT_WORLD,
  scope:'terrain-v1',sourceHashes:[],provenanceSha256:PILOT_TERRAIN_BODY};
 const ground=await project(w,{worldId:PILOT_WORLD,manifest:input.manifest,records:input.tiles,atlas});
 NEED(ground.chunks.length===input.tiles.length&&ground.chunks.every(c=>c.kind===10&&c.count===600),'AGW2 original C1 surface mesh readback inputs');
 const pieces=[],chunks=[],pages=[];let total=0;
 const range=(data,c)=>{chunks.push({...c,slot:chunks.length,first:total/7,count:data.length/7});pieces.push(data);total+=data.length;};
 const mesh=(m,c)=>range(m.data,{...c,origin:m.origin,min:m.min,max:m.max,near:true});
 const cut=input.edited?await projectHillside(w,{manifest:input.manifest,tiles:input.tiles.filter(t=>HCL_TILES.has(t.key)),objects:input.cutObjects},project):null;
 for(const c of ground.chunks){
  if(cut&&c.sourceHash===HOST_ORIGINAL)continue;
  range(ground.verts.subarray(c.first*7,(c.first+c.count)*7),c);
 }
 if(cut){
  const special=cut.chunks.filter(c=>c.kind==='hillside-cut'||c.kind==='successor-exterior');
  NEED(special.length===3&&special[0].sourceHash===CUT&&special.every(c=>c.sourceHash!==HOST_ORIGINAL),'AGW2 exact hillside replacement only');
  for(const c of special){
   if(c.materialPage){pages.push(cut.atlas.pages[c.materialPage-1]);}
   range(cut.verts.subarray(c.first*7,(c.first+c.count)*7),{...c,materialPage:c.materialPage?pages.length:0});
  }
 }
 for(const p of input.buildings){
  const m=exterior(p.model,{materialId:materialIds,maxFaces:8192});pages.push(await weatherPage(p.sourceHash,p.visual));
  mesh(m,{kind:'successor-exterior',sourceHash:p.sourceHash,parcel:p.parcel,domain:DOMAIN,materialPage:pages.length});
 }
 if(input.historicObject){
  const h=input.historicObject,b=input.buildings.find(p=>p.parcel===HISTORIC);
  NEED(h.parcel_id===HISTORIC&&h.base_raw_sha256===b?.sourceHash&&h.doors.length===16&&h.doors[0].door_id===FRONT&&
   h.removed_collider_record_sha256.length===2&&h.source_visual_deck_replacement==='source exterior mesh had no intermediate decks; retained byte-for-byte','AGW2 exact historic visual/solid overlay');
  pages.push(await authoredInteriorPage(HISTORIC_RAW));
  const meta={stageId:HISTORIC_RAW,sourceOverlaySha256:HISTORIC_RAW,materialPage:pages.length,interiorRevision:generation};
  mesh(exactPrisms(h),{kind:'successor-interior-static',sourceHash:HISTORIC_RAW,doorId:null,doorState:null,...meta});
  for(const d of h.doors){
   const state=d.door_id===FRONT&&states.historic===2?'closed':'open',s=d.state_payloads[state];
   mesh(exactPrisms(s),{kind:'successor-interior-leaf',sourceHash:await sha(serialized(s)),doorId:d.door_id,doorState:state,...meta});
  }
 }
 for(const h of input.fixed){pages.push(await authoredInteriorPage(h.pin.sha));await projectFixedHouse(h,generation,pages.length,mesh);}
 if(streets){
  const {projectWestPaving}=await import('./west-unified-paving.mjs');
  for(const m of await projectWestPaving(streets,input,ground,cut))mesh(m,{kind:'road',sourceHash:m.sourceHash,terrainHash:m.terrainHash,materialPage:0,domain:m.domain});
 }
 NEED(pages.length<=31&&total*4<=8*1024*1024,'AGW2 original GPU resident geometry/page cap');
 const verts=new Float32Array(total);let offset=0;for(const b of pieces){verts.set(b,offset);offset+=b.length}
 const base={verts,chunks,atlas:{...ground.atlas,pages},manifest:{...ground.manifest,worldId:PILOT_CONTEXT,contextId:PILOT_CONTEXT,terrainWorldId:PILOT_WORLD,
  domain:DOMAIN,canonicalWorld:false,weatherArt:true},sourceHashes:chunks.map(c=>c.sourceHash)};
 return heavyToken?projectInterior(base,{token:heavyToken,west:input.west,generation}):base;
}
export const expectedWestGPU=expectedEnsembleGpu;
export function verifyWestGPU(a,e,c){
 verifyEnsembleGpuAudit(a,e,c);verifyFixedGPU(a);
 const cut=a.batches.filter(b=>b.kind==='hillside-cut');
 NEED(cut.length===(c.rawHashes.includes(LOWER)?1:0)&&cut.every(b=>b.sourceHash===CUT&&b.count===816)&&
      (cut.length===0||a.batches.every(b=>b.sourceHash!==HOST_ORIGINAL)),'A02 must never retain the uncut original host in east');
}
