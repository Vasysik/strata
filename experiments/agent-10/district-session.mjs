// A10 runtime orchestration. No generated geometry, movement solver or authoritative state.
// The successor producer/renderer/A07 API is provisional until their reviewed implementations land.
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const id=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)&&x!=='0'.repeat(64);
const xyz=p=>Array.isArray(p)&&p.length===3&&p.every(Number.isSafeInteger);
const sorted=x=>[...x].sort();
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const catalog=c=>{
 need(c&&id(c.worldId)&&Array.isArray(c.planHashes)&&c.planHashes.length<=64&&c.planHashes.every(id)&&new Set(c.planHashes).size===c.planHashes.length,'Invalid district plan catalog');
 const entries=Object.entries(c.tileHashes??{});
 need(entries.length>0&&entries.length<=64&&entries.every(([k,h])=>/^-?(0|[1-9][0-9]*),-?(0|[1-9][0-9]*)$/.test(k)&&id(h))&&new Set(entries.map(x=>x[1])).size===entries.length,'Invalid district tile catalog');
 return {worldId:c.worldId,planHashes:sorted(c.planHashes),tileHashes:Object.fromEntries(entries.sort(([a],[b])=>a.localeCompare(b)))};
};
const same=(a,b)=>equal(catalog(a),catalog(b));
const chunk=p=>Math.floor(p[0]/10000)+','+Math.floor(p[2]/10000);
function checkedWindow(w,world){
 need(w&&w.physics&&w.render&&w.expected&&w.physics.worldId===world&&Number.isSafeInteger(w.physics.revision)&&w.physics.revision>=0,'Wrong district window/world/revision');
 const c=catalog(w.expected);
 need(c.worldId===world&&Array.isArray(w.physics.plans)&&Array.isArray(w.physics.tiles),'Incomplete district records');
 const planHashes=w.physics.plans.map(p=>{need(p.plan.worldId===world&&id(p.plan.sourceHash)&&Array.isArray(p.colliders)&&p.colliders.every(x=>x.sourceHash===p.plan.sourceHash),'Plan/collider lineage');return p.plan.sourceHash;});
 const tiles=w.physics.tiles.map(t=>{need(t.worldId===world&&Array.isArray(t.chunk)&&t.chunk.length===2&&t.chunk.every(Number.isSafeInteger)&&id(t.sourceHash),'Terrain lineage');return [t.chunk.join(','),t.sourceHash];});
 need(new Set(tiles.map(x=>x[0])).size===tiles.length&&same(c,{worldId:world,planHashes,tileHashes:Object.fromEntries(tiles)}),'Physics/producer window mismatch');
 return c;
}
function poseKey(s){
 const p=s.pose;need(p&&Array.isArray(p.feet)&&p.feet.length===3,'Missing A07 physical pose');
 need(Array.isArray(s.feet)&&Array.isArray(s.eye)&&Array.isArray(p.velocity),'Missing A07 continuity fields');
 return JSON.stringify({tick:String(s.tick),feet:s.feet,eye:s.eye,velocity:p.velocity,stance:p.stance,flags:p.flags,global:p.feet.map(String),yaw:p.yaw,pitch:p.pitch,grounded:s.grounded,recoveries:String(s.recoveries),droppedEvents:String(s.droppedEvents)});
}
export function createDistrictSession({world,renderer,physics,fetchWindow,verifyGpu,pauseInput,onStatus=()=>{}}){
 need(id(world)&&typeof fetchWindow==='function'&&typeof verifyGpu==='function'&&typeof pauseInput==='function','District dependencies missing');
 for(const k of ['auditGpu','replaceScene','pause'])need(typeof renderer?.[k]==='function','A02 district API absent: '+k);
 for(const k of ['loadDistrict','replaceDistrict','streamStatus','snapshot','advance'])need(typeof physics?.[k]==='function','A07 district API absent: '+k);
 let active=null,busy=false,fatal=false,closed=false,request=0,controller=null,blocked=false;
 const status=()=>({world,ready:!!active&&!fatal&&!closed,busy,blocked,fatal,revision:active?.physics.revision??null});
 function report(){onStatus(status());}
 function stop(){pauseInput();renderer.pause(true);blocked=true;report();}
 async function audit(w,c){
  const a=await renderer.auditGpu();
  need(a?.backend==='WebGL2'&&same(a.sourceCatalog,c),'GPU/physics exact district mismatch');
  // Caller must verify real A02 readback bytes against independent A05/A03
  // streams and A06 textures. Catalog equality alone is insufficient.
  await verifyGpu(a,w);
  return a.sourceCatalog;
 }
 async function installInitial(w){
  need(!active&&!busy&&!closed&&!fatal,'Initial district already installed');
  const c=checkedWindow(w,world);busy=true;stop();
  try{
   const proof=await audit(w,c);
   const p=await physics.loadDistrict(w.physics,proof);
   poseKey(p);need(p.recoveries===0n&&p.droppedEvents===0n,'Invalid initial physical state');
   need(physics.streamStatus().revision===w.physics.revision,'Initial revision mismatch');
   active=w;blocked=false;return p;
  }catch(e){fatal=true;throw e;}finally{busy=false;report();}
 }
 async function requestAt(feet){
  need(active&&!fatal&&!closed&&xyz(feet),'District unavailable');
  if(busy)return false;
  const serial=++request;controller?.abort();controller=new AbortController();
  const signal=controller.signal;const previous=active;
  // Rendering and physics remain on the old audited window while fetching.
  let next;
  try{next=await fetchWindow(feet,{signal,revision:previous.physics.revision+1});}catch(e){if(signal.aborted||closed)return false;throw e;}
  if(signal.aborted||closed||serial!==request||active!==previous)return false;
  const old=checkedWindow(previous,world),c=checkedWindow(next,world);
  need(next.physics.revision===previous.physics.revision+1,'Nonsequential district revision');
  if(same(old,c))return false;
  for(const [k,h] of Object.entries(old.tileHashes))if(k in c.tileHashes)need(c.tileHashes[k]===h,'Overlapping canonical tile changed');
  // A07 decides whether the new collider window is physically admissible.
  // Never advance while asynchronous GPU/physics mutation is in progress.
  busy=true;stop();const before=poseKey(physics.snapshot());let physicsChanged=false;
  try{
   const live=physics.snapshot().pose.feet.map(Number);
   need(xyz(live)&&c.tileHashes[chunk(live)],'Window would unload current player');
   await renderer.replaceScene(next.render);
   const proof=await audit(next,c);
   await physics.replaceDistrict(next.physics,proof);
   physicsChanged=true;
   need(physics.streamStatus().revision===next.physics.revision&&poseKey(physics.snapshot())===before,'A07 replacement changed continuous state');
   active=next;blocked=false;return true;
  }catch(e){
   // A07 replace is required to be atomic. Never resume if we cannot prove
   // it remained unchanged, or if the old GPU scene cannot be re-audited.
   if(physicsChanged||poseKey(physics.snapshot())!==before||physics.streamStatus().revision!==previous.physics.revision){fatal=true;throw e;}
   try{await renderer.replaceScene(previous.render);await audit(previous,old);}catch(rollback){fatal=true;throw Error('District rollback failed: '+rollback.message);}
   blocked=false;throw e;
  }finally{busy=false;report();}
 }
 function advance(sample){
  need(active&&!fatal&&!closed,'District unavailable');
  if(busy||blocked)return null;
  const result=physics.advance(sample.ns,sample.input);
  const state=physics.streamStatus();
  if(state.blocked){stop();}
  if(state.revision!==active.physics.revision){fatal=true;stop();throw Error('Physics window changed outside A10');}
  return result;
 }
 function resume(){
  need(active&&!fatal&&!closed&&!busy&&!blocked,'District not safe to resume');
  renderer.pause(false);
 }
 function close(){closed=true;controller?.abort();request++;stop();}
 return {installInitial,requestAt,advance,resume,close,status};
}
