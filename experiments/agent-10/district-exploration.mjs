// Player-facing discoveries. Inputs are already verified producer projections.
// No generation, placement, physics, or invention of historical events.
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const id=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)&&x!=='0'.repeat(64);
const xyz=p=>Array.isArray(p)&&p.length===3&&p.every(Number.isSafeInteger);
const inside=(p,r)=>p.every((v,i)=>v>=r.min[i]&&v<r.max[i]);
const globalRoom=(r,origin)=>{need(id(r.id)&&xyz(r.min)&&xyz(r.max)&&r.min.every((v,i)=>v<r.max[i]),'Invalid canonical room');const min=r.min.map((v,i)=>v+origin[i]),max=r.max.map((v,i)=>v+origin[i]);need(xyz(min)&&xyz(max),'Room outside integer limits');return {id:r.id,min,max};};
export function createExploration(world,graph,plans){
 need(id(world)&&graph?.world===world&&Array.isArray(graph.events)&&graph.events.length<=65536&&Array.isArray(graph.epochs)&&graph.epochs.length<=100,'Invalid exploration graph');
 const events=new Map(),epochs=new Map(),buildings=new Map(),rooms=new Map(),visited=new Set();
 for(const ep of graph.epochs){need(Number.isInteger(ep.epoch)&&!epochs.has(ep.epoch)&&Number.isInteger(ep.year)&&typeof ep.name==='string'&&Array.isArray(ep.parcels),'Invalid history epoch');epochs.set(ep.epoch,ep);}
 for(const e of graph.events){need(id(e.id)&&!events.has(e.id)&&epochs.has(e.epoch)&&Number.isInteger(e.stage)&&Array.isArray(e.predecessors)&&e.predecessors.length<=64,'Invalid history event');events.set(e.id,e);}
 const final=epochs.get(Math.max(...epochs.keys()));need(final,'Missing final epoch');
 const parcelById=new Map(final.parcels.map(p=>[p.id,p]));
 need(parcelById.size===final.parcels.length,'Duplicate parcel');
 need(Array.isArray(plans)&&plans.length<=64,'Too many active plans');
 function lineage(p){
  const found=new Set(),pending=[p.history];
  while(pending.length){
   const key=pending.pop();if(found.has(key))continue;
   const e=events.get(key);need(e,'Missing historical predecessor');found.add(key);
   for(const parent of e.predecessors){const prev=events.get(parent);need(prev&&(prev.epoch<e.epoch||(prev.epoch===e.epoch&&prev.stage<e.stage)),'Noncausal history');pending.push(parent);}
  }
  return [...found].map(k=>events.get(k)).sort((a,b)=>a.epoch-b.epoch||a.stage-b.stage||(a.id<b.id?-1:1)).map(e=>({...e,year:epochs.get(e.epoch).year,era:epochs.get(e.epoch).name}));
 }
 for(const p of plans){
  need(p.worldId===world&&id(p.building)&&id(p.parcel)&&id(p.history)&&p.plan?.worldId===world&&id(p.plan.sourceHash)&&xyz(p.plan.origin)&&!buildings.has(p.plan.sourceHash),'Invalid verified BuildingPlan projection');
  const parcel=parcelById.get(p.parcel),head=events.get(p.history);
  need(parcel?.history===p.history&&head?.parcel===p.parcel,'Building has no final parcel lineage');
  need(Array.isArray(p.plan.rooms)&&p.plan.rooms.length>0&&p.plan.rooms.length<=65536,'Invalid rooms');
  const b={planHash:p.plan.sourceHash,building:p.building,parcel:p.parcel,history:lineage(p),birthEpoch:parcel.birth_epoch,age:parcel.age_years,abandoned:parcel.abandoned===true,rooms:[]};
  for(const raw of p.plan.rooms){
   const room=globalRoom(raw,p.plan.origin);need(!rooms.has(room.id),'Duplicate room across plans');
   const entry={...room,planHash:b.planHash};rooms.set(room.id,entry);b.rooms.push(entry);
  }
  buildings.set(b.planHash,b);
 }
 let current=null,lastTick=-1,selected=null;
 function observe(s){
  need(s&&s.world===world&&xyz(s.feet)&&Number.isSafeInteger(s.tick)&&s.tick>=lastTick,'Invalid physical exploration sample');
  lastTick=s.tick;current=null;
  if(s.grounded&&s.room!==null){
   const r=rooms.get(s.room);
   if(r&&r.planHash===s.planHash&&inside(s.feet,r))current={room:r.id,planHash:r.planHash,feet:[...s.feet]};
  }
  return current;
 }
 function discover(){need(current,'Historical evidence requires a grounded visit to a verified room');visited.add(current.planHash);selected=current.planHash;return buildings.get(selected);}
 function restore(notes){
  // Only caller-supplied A09-verified note projections may restore discoveries.
  for(const n of notes){need(n.status==='signed-local-pending'&&n.replicated===0&&xyz(n.feet)&&id(n.id),'Unverified note projection');const matches=[...rooms.values()].filter(r=>inside(n.feet,r));if(matches.length===1){visited.add(matches[0].planHash);selected=matches[0].planHash;}}
 }
 const canNote=()=>!!current&&visited.has(current.planHash);
 const canDiscover=()=>!!current&&!visited.has(current.planHash);
 return {observe,discover,restore,canNote,canDiscover,current:()=>current,history:()=>selected?buildings.get(selected):null,discovered:()=>[...visited].map(h=>buildings.get(h))};
}
