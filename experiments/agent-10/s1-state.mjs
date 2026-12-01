function createS1(){
 const hex=x=>typeof x==="string"&&/^[0-9a-f]{64}$/.test(x)&&x!=="0".repeat(64);
 const coord=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isSafeInteger);
 const need=(condition,message)=>{if(!condition)throw Error(message);};
 const sameSet=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length>0&&a.length<=4096&&a.length===b.length&&a.every(hex)&&b.every(hex)&&new Set(a).size===a.length&&new Set(b).size===b.length&&a.every(x=>b.includes(x));
 // Presentation DTO checks, not a second canonical record codec.
 function bind(scene,graph){
  need(scene&&scene.stage==="s1-offline"&&hex(scene.world)&&scene.manifestVerified===true,"A01 manifest/commitments not verified");
  need(graph?.schema==="a04-s1-v2"&&graph.world===scene.world,"A04 WorldId/schema mismatch");
  need(hex(scene.planHash)&&hex(scene.parcel)&&hex(scene.history)&&hex(scene.building),"Missing A05 source identities");
  need(scene.render?.world===scene.world&&scene.physics?.world===scene.world&&scene.render.planHash===scene.planHash&&scene.physics.planHash===scene.planHash,"A02/A07 building source mismatch");
  need(sameSet(scene.render.terrainHashes,scene.physics.terrainHashes),"A02/A07 TerrainTile source mismatch");
  need(scene.materials?.world===scene.world&&scene.materials.planHash===scene.planHash&&hex(scene.materials.atlasHash),"A06 material source mismatch");
  need(Array.isArray(graph.events)&&graph.events.length<=65536&&Array.isArray(graph.epochs)&&graph.epochs.length<=100,"History bounds");
  const epochs=new Map(),events=new Map();
  for(const ep of graph.epochs){need(ep&&Number.isInteger(ep.epoch)&&ep.epoch>=0&&typeof ep.name==="string"&&ep.name.length<=200&&Number.isInteger(ep.year)&&!epochs.has(ep.epoch)&&Array.isArray(ep.parcels)&&ep.parcels.length<=65536,"Invalid epoch");epochs.set(ep.epoch,ep);}
  for(const e of graph.events){need(e&&hex(e.id)&&hex(e.subject)&&coord(e.anchor)&&epochs.has(e.epoch)&&Number.isInteger(e.stage)&&e.stage>=1&&e.stage<=13&&Number.isInteger(e.kind)&&e.kind>=1&&e.kind<=9&&Number.isInteger(e.cause)&&e.cause>=1&&e.cause<=7&&(e.parcel===null||hex(e.parcel))&&Array.isArray(e.predecessors)&&e.predecessors.length<=64&&new Set(e.predecessors).size===e.predecessors.length&&e.predecessors.every(hex)&&!events.has(e.id),"Invalid history event");events.set(e.id,e);}
  for(const e of events.values())for(const id of e.predecessors){const p=events.get(id);need(p&&(p.epoch<e.epoch||(p.epoch===e.epoch&&p.stage<e.stage)),"Missing/forward predecessor");}
  const last=epochs.get(Math.max(...epochs.keys()));need(last,"No epoch");
  const parcel=last.parcels.find(p=>p?.id===scene.parcel);
  need(parcel&&parcel.c1_typology===1&&parcel.history===scene.history&&coord(parcel.entrance),"A05 parcel not in final A04 history");
  const head=events.get(scene.history);need(head&&head.parcel===parcel.id,"Parcel history reference mismatch");
  const selected=new Set(),pending=[head.id];
  while(pending.length){const id=pending.pop();if(selected.has(id))continue;selected.add(id);for(const p of events.get(id).predecessors)pending.push(p);}
  const history=[...selected].map(id=>events.get(id)).sort((a,b)=>a.epoch-b.epoch||a.stage-b.stage||(a.id<b.id?-1:1)).map(e=>({...e,year:epochs.get(e.epoch).year,era:epochs.get(e.epoch).name}));
  const route=scene.route;
  need(route&&hex(route.entryPortal)&&hex(route.stairPortal)&&hex(route.roomPortal)&&hex(route.room)&&new Set([route.entryPortal,route.stairPortal,route.roomPortal]).size===3&&coord(route.spawnFeet),"Missing A05/A07 route metadata");
  return {world:scene.world,building:scene.building,planHash:scene.planHash,parcel:scene.parcel,history,route};
 }
 const newRun=()=>({phase:0,lastTick:-1,feet:null,discovered:false,notes:[],trace:[],room:null});
 // Only actual controller snapshots/events are accepted by the UI. Never drive/teleport the controller.
 function observe(bound,s,snapshot){
  need(snapshot&&snapshot.world===bound.world&&snapshot.planHash===bound.planHash&&coord(snapshot.feet)&&Number.isSafeInteger(snapshot.tick)&&snapshot.tick>=s.lastTick&&Array.isArray(snapshot.crossings)&&snapshot.crossings.length<=32,"Invalid A07 snapshot");
  if(snapshot.tick===s.lastTick){need(snapshot.crossings.length===0&&s.feet&&snapshot.feet.every((v,i)=>v===s.feet[i]),"Duplicate tick changed pose/events");return s;}
  let phase=s.phase;
  const r=bound.route;
  for(const ev of snapshot.crossings){need(ev&&hex(ev.portal)&&["in","out"].includes(ev.direction),"Invalid A07 portal event");
   if(phase===1&&ev.portal===r.entryPortal&&ev.direction==="in")phase=2;
   else if(phase===2&&ev.portal===r.stairPortal&&ev.direction==="in")phase=3;
   else if(phase===3&&ev.portal===r.roomPortal&&ev.direction==="in")phase=4;
   else if(phase===6&&ev.portal===r.roomPortal&&ev.direction==="out")phase=7;
   else if(phase===7&&ev.portal===r.stairPortal&&ev.direction==="out")phase=8;
   else if(phase===8&&ev.portal===r.entryPortal&&ev.direction==="out")phase=9;
   else if(phase>=2&&phase<6&&ev.portal===r.entryPortal&&ev.direction==="out")phase=1;
  }
  if(phase===0&&snapshot.room===null&&snapshot.feet.every((v,i)=>Math.abs(v-r.spawnFeet[i])<=100))phase=1;
  need(snapshot.room===null||hex(snapshot.room),"Invalid A07 room ID");
  if(phase===9&&snapshot.room===null&&Math.hypot(...snapshot.feet.map((v,i)=>v-r.spawnFeet[i]))<=150)phase=10;
  const trace=[...s.trace,{tick:snapshot.tick,feet:[...snapshot.feet],phase}].slice(-2048);
  return {...s,phase,lastTick:snapshot.tick,feet:[...snapshot.feet],room:snapshot.room,trace};
 }
 function discover(bound,s){need(s.phase===4&&s.room===bound.route.room,"Historical evidence requires room visit");return {...s,phase:5,discovered:true};}
 function note(bound,s,text){
  need(s.phase>=5&&s.discovered&&s.feet&&s.notes.length<128&&typeof text==="string"&&text.trim().length>0&&!/[\u0000-\u001f\u007f-\u009f]/.test(text),"Invalid local draft");
  // UTF-8 bytes, not JS character count. SignedEvent is owned by A09.
  const bytes=Array.from(text).reduce((n,c)=>n+(c.codePointAt(0)<128?1:c.codePointAt(0)<2048?2:c.codePointAt(0)<65536?3:4),0);
  need(bytes<=998&&!Array.from(text).some(c=>{const cp=c.codePointAt(0);return cp>=0xd800&&cp<=0xdfff;}),"Draft exceeds C1 note text limit or invalid UTF-8");
  return {...s,phase:s.phase===5&&s.room===bound.route.room?6:s.phase,notes:[...s.notes,{world:bound.world,parcel:bound.parcel,history:bound.history.at(-1).id,feet:[...s.feet],text:text.trim(),status:"unsigned-local-draft"}]};
 }
 return {bind,newRun,observe,discover,note};
}
export const s1=createS1();
