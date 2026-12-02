import {tileKey,validRegion,NATURE_CONTEXT} from './region-cache.mjs';
// One in-flight worker request. Replacing a viewport immediately removes
// queued stale jobs; an unavoidable in-progress WASM call may finish, but
// its result never enters an obsolete viewport. No unbounded task queue.
export function createRegionClient(worker,{onRegion,onError=()=>{},maxTiles=16}={}){
 if(!Number.isInteger(maxTiles)||maxTiles<1||maxTiles>32||typeof onRegion!=='function')throw Error('viewport budget');
 let desired=new Map(),received=new Set(),pending=null,seq=0,closed=false;
 function pump(){
  if(closed||pending)return;
  const q=[...desired.values()].find(x=>!received.has(x.key));if(!q)return;
  pending={...q,id:++seq};worker.postMessage({type:'region',id:seq,rx:q.rx,rz:q.rz,level:q.level});
 }
 worker.onmessage=({data:m})=>{
  if(closed||!pending||m.id!==pending.id)return;
  const p=pending;pending=null;
  if(desired.has(p.key)){
   received.add(p.key);
   if(m.error)onError(p,m.error);
   else if(m.region?.key!==p.key||m.region?.context!==NATURE_CONTEXT)onError(p,'foreign region reply');
   else onRegion(m.region,m.stats);
  }
  pump();
 };
 worker.onerror=e=>{if(!closed){closed=true;pending=null;worker.terminate();onError(null,e.message||'region worker error');}};
 return Object.freeze({update(list){
  if(closed)return;
  if(!Array.isArray(list)||list.length>maxTiles)throw Error('excessive viewport');
  const next=new Map();for(const q of list){if(!validRegion(q.rx,q.rz,q.level))throw Error('invalid viewport region');const key=tileKey(q.rx,q.rz,q.level);if(next.has(key))throw Error('duplicate viewport region');next.set(key,{...q,key});}
  desired=next;received=new Set([...received].filter(k=>desired.has(k)));pump();
 },stats:()=>({desired:desired.size,received:received.size,pending:pending?.key??null}),close(){if(!closed){closed=true;desired.clear();received.clear();worker.terminate();}}});
}
