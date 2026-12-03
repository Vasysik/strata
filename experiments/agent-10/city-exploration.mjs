// Historical UI over actual A04 development events and decoded A05 room bounds.
const need=(v,m)=>{if(!v)throw Error(m);};
const inside=(p,r,o)=>p.every((v,i)=>v>=r.min[i]+o[i]&&v<r.max[i]+o[i]);
export const cityModel={
 newRun:()=>({phase:0,lastTick:-1,feet:null,room:null,planHash:null,notes:[]}),
 observe(bound,run,s){need(s.world===bound.contextId&&Number.isSafeInteger(s.tick)&&s.tick>=run.lastTick&&Array.isArray(s.feet)&&s.feet.every(Number.isSafeInteger),'Physical city sample');if(s.tick===run.lastTick&&run.feet)need(s.feet.every((v,i)=>v===run.feet[i]),'Feet changed without tick');return {...run,phase:1,lastTick:s.tick,feet:s.feet.slice(),room:s.room,planHash:s.planHash};}
};
export function createCityExploration(bound,graph,plans){
 need(graph.canonical_world===false&&graph.source_world===bound.sourceWorld&&Array.isArray(graph.events)&&graph.events.length===208&&plans.length===63,'Exact development history');
 const events=new Map(graph.events.map(e=>[e.id,e])),byPlan=new Map(plans.map(p=>[p.sourceHash,p])),visited=new Set();
 need(events.size===208&&byPlan.size===63,'Duplicate city identity');
 const lotById=new Map(graph.frames.at(-1).towns.flatMap(t=>t.lots.map(l=>[l.id,l])));
 const cache=new Map();
 function lineage(p){
  if(cache.has(p.sourceHash))return cache.get(p.sourceHash);
  const l=lotById.get(p.parcel);need(l?.building===p.sourceBuilding&&l.construction===p.construction&&l.state_event===p.stateEvent,'Actual city lineage');
  const seen=new Set(),pending=[p.stateEvent,p.construction];
  while(pending.length){const id=pending.pop();if(seen.has(id))continue;const e=events.get(id);need(e,'Missing historical predecessor');seen.add(id);for(const parent of e.predecessors){const prev=events.get(parent);need(prev&&prev.epoch<=e.epoch,'Invalid historical predecessor');pending.push(parent);}}
  const history=[...seen].map(id=>events.get(id)).sort((a,b)=>a.epoch-b.epoch||String(a.id).localeCompare(String(b.id)));
  const result={planHash:p.sourceHash,parcel:p.parcel,building:p.building,use:p.use,age:p.ageEpoch+' исторических эпох',abandoned:p.abandoned,history};
  cache.set(p.sourceHash,result);return result;
 }
 for(const p of plans)lineage(p);
 let current=null,selected=null;
 function observe(s){current=null;if(s.grounded&&s.planHash&&s.room){const p=byPlan.get(s.planHash),r=p?.rooms.find(x=>x.id===s.room);if(r&&inside(s.feet,r,p.origin))current={planHash:p.sourceHash,room:r.id,feet:s.feet.slice()};}return current;}
 function discover(){need(current,'Visit actual building room first');visited.add(current.planHash);selected=current.planHash;return lineage(byPlan.get(selected));}
 function restore(notes){for(const n of notes){need(n.status==='signed-local-pending'&&n.replicated===0,'Verified local note required');const matches=plans.filter(p=>p.rooms.some(r=>inside(n.feet,r,p.origin)));if(matches.length===1){visited.add(matches[0].sourceHash);selected=matches[0].sourceHash;}}}
 return {observe,discover,restore,canNote:()=>!!current&&visited.has(current.planHash),canDiscover:()=>!!current&&!visited.has(current.planHash),current:()=>current,history:()=>selected?lineage(byPlan.get(selected)):null,discovered:()=>[...visited].map(h=>lineage(byPlan.get(h)))};
}
