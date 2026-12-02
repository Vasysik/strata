// A02 render-only residency scheduler. A10 supplies A01-admitted terrain
// and actual A05 exterior records; no generation, physics or camera mutation.
export function createHorizonStream(renderer,provider){
 const desired=new Map(),resident=new Set(),failed=new Map();
 let closed=false,pending=null,center=null,loads=0,evictions=0,cancelled=0,generation=0;
 const need=(v,m)=>{if(!v)throw Error(m);};
 function pump(){
  if(closed||pending)return;
  const candidate=[...desired.values()].find(c=>!resident.has(c.key)&&!failed.has(c.key));
  if(!candidate)return;
  const controller=new AbortController(),job={candidate,controller};pending=job;
  Promise.resolve().then(async()=>{
   const data=await provider.load(candidate,controller.signal);
   controller.signal.throwIfAborted();
   if(closed||pending!==job||!desired.has(candidate.key))throw new DOMException("Stale horizon","AbortError");
   await renderer.putVisual(candidate.key,data.spec,data.expected??[],controller.signal);
   if(closed||!desired.has(candidate.key)){renderer.evictVisual(candidate.key);cancelled++;return;}
   resident.add(candidate.key);loads++;
  }).catch(e=>{if(controller.signal.aborted||closed)cancelled++;else failed.set(candidate.key,String(e));})
  .finally(()=>{if(pending===job)pending=null;if(!closed)setTimeout(pump,0);});
 }
 function update(eyeCm){
  if(closed)return;
  const eye=eyeCm.map(Number);need(eye.length===3&&eye.every(Number.isSafeInteger),"Visual camera coordinates");
  // Actual physics camera only; turning does not unload the opposite street.
  const xz=[eye[0],eye[2]];
  // A15m visual hysteresis prevents a cm of physical jitter at a chunk
  // boundary from loading/evicting a complete 13-tile column.
  if(center&&xz.every((v,i)=>v>=center[i]*10000-1500&&v<(center[i]+1)*10000+1500))return;
  const nextCenter=xz.map(v=>Math.floor(v/10000));
  const next=provider.candidates(eye);
  need(Array.isArray(next)&&next.length<=240&&new Set(next.map(c=>c.key)).size===next.length,"Horizon candidate budget");
  center=nextCenter;generation++;
  desired.clear();for(const c of next)desired.set(c.key,c);
  if(pending&&!desired.has(pending.candidate.key))pending.controller.abort();
  for(const key of resident)if(!desired.has(key)){renderer.evictVisual(key);resident.delete(key);evictions++;}
  for(const key of failed.keys())if(!desired.has(key))failed.delete(key);
  pump();
 }
 const stats=()=>({generation,center:center?.slice()??null,desired:desired.size,resident:resident.size,pending:pending?1:0,settled:!pending&&resident.size+failed.size===desired.size,loads,evictions,cancelled,failures:Object.fromEntries(failed),gpu:renderer.visualStats()});
 return {update,stats,async audit(){need(!pending&&resident.size===desired.size&&!failed.size,"Visual horizon incomplete");return renderer.auditVisual();},close(){closed=true;pending?.controller.abort();for(const key of resident)renderer.evictVisual(key);resident.clear();desired.clear();}};
}
