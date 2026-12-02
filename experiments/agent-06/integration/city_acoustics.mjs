// DEV-only acoustic metadata consumer. No physics mutation or invented sound source.
const id=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
const need=(v,m)=>{if(!v)throw Error(m);};
const zero='0'.repeat(64);
export function createCityAcoustics(doc,scene,plans){
 need(doc.schema==='strata-a06-dev-acoustics-v1'&&doc.canonicalWorld===false&&doc.contextId===scene.contextId&&doc.sourceCitySha256===scene.citySha256&&doc.sourceWorld===scene.sourceWorld,'Acoustic context mismatch');
 const materials=new Map(doc.materials.map(m=>[m.id,m])),by=new Map();
 need(materials.size===6&&Object.keys(doc.plans).length===Object.keys(plans).length,'Acoustic coverage');
 for(const p of Object.values(plans)){
  const a=doc.plans[p.sourceHash];
  need(a?.building===p.building&&a.parcel===p.parcel&&a.stateEvent===p.stateEvent&&a.sourceBuilding===p.sourceBuilding&&a.rooms.length===p.rooms.length,'Acoustic plan mismatch');
  const rooms=new Map(a.rooms.map(r=>[r.id,r]));
  need(rooms.size===p.rooms.length,'Acoustic room duplicate');
  for(const r of p.rooms){const m=rooms.get(r.id);need(m&&JSON.stringify(m.bounds_cm)===JSON.stringify([...r.min,...r.max])&&Number.isFinite(m.rt60_hint_ms)&&m.rt60_hint_ms>=150&&m.rt60_hint_ms<=3000&&m.exteriorLeak>=0&&m.exteriorLeak<=1,'Acoustic room bounds');}
  by.set(p.sourceHash,{rooms,environment:a.environment,portals:a.portals});
 }
 function sample(found,material,feet,grounded,parcels){
  const m=materials.get(material);
  let profile=found?by.get(found.planHash):null;
  // Exterior atmosphere is local to nearest admitted historical parcel.
  if(!profile){let best=Infinity;for(const parcel of parcels){const p=plans[parcel];if(!p)continue;const d=(feet[0]-p.origin[0])**2+(feet[2]-p.origin[2])**2;if(d<best){best=d;profile=by.get(p.sourceHash);}}}
  const env=profile?.environment??doc.terrainEnvironment,room=found?profile?.rooms.get(found.room):null;
  need(!found||room,'Unknown active acoustic room');
  const leak=room?room.exteriorLeak:1;
  return {wind:(.20+.40*env.cloud/1000)*leak,rain:env.rain/1000*leak,hum:0,pan:0,
   stepHz:grounded?m?.step_hz??null:null,stepDecayMs:grounded?m?.step_decay_ms??null:null,
   rt60Ms:room?.rt60_hint_ms??0,room:room?.id??null,exteriorLeak:leak,material:material??null};
 }
 return Object.freeze({sample,roomCount:[...by.values()].reduce((n,p)=>n+p.rooms.size,0)});
}
