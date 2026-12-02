// A10 orchestration of exact A01/A03 provider and A02/A07 transactional runtime.
// This 004 regression keeps its original building and support tiles resident.
// No new city plans are substituted; the successor will provide its own closure.
import {openWorldRuntime,createChunkStream} from './terrain/world-stream.mjs';
import {openTerrainPages} from './terrain/terrain-stream.mjs';
import {checkGpuAudit} from './s1-gpu-audit.mjs';
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const key=t=>t.chunk.join(',');
const chunk=p=>p.map((v,i)=>i===1?0:Math.floor(Number(v)/10000)).filter((_,i)=>i!==1).join(',');
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const catalog=c=>({worldId:c.worldId,planHashes:[...(c.planHashes??[c.planHash])].sort(),tileHashes:Object.fromEntries(Object.entries(c.tileHashes).sort(([a],[b])=>a.localeCompare(b)))});
const recKey=r=>{const d=new DataView(r.bytes.buffer,r.bytes.byteOffset,r.bytes.byteLength);return String(d.getBigInt64(34,true))+','+String(d.getBigInt64(42,true));};
const poseKey=s=>JSON.stringify({tick:String(s.tick),feet:s.pose.feet.map(String),eye:s.eye,velocity:s.pose.velocity,stance:s.pose.stance,yaw:s.pose.yaw,pitch:s.pose.pitch,recoveries:String(s.recoveries),droppedEvents:String(s.droppedEvents)});
export async function openDistrictStream({renderer,sim,renderScene,physics,manifest,generator,parameters,wasmBytes,expectedBatches,baseAudit}){
 const provider=await openTerrainPages(new URL('./terrain/',import.meta.url),physics.worldId,'36185274197400813378bbf606a11481c72713a43e343abbf6b59f33bb1ab653');
 const world=await openWorldRuntime(wasmBytes,{worldId:physics.worldId,manifest,generator,parameters});
 const loader=createChunkStream(world,{expectedHash:provider.expectedHash,getTile:provider.getTile,maxInflight:4});
 const pinned=new Map(physics.tiles.map(t=>[key(t),t]));
 const pinnedRecords=new Map(renderScene.records.filter(r=>r.kind===10).map(r=>[recKey(r),r]));
 const plans=renderScene.records.filter(r=>r.kind!==10);
 let generation=0,center=null,working=null,busy=false,error=null,closed=false,liveAudit=baseAudit,proofs=[],phase='idle',phaseAt=performance.now(),maxPrepareMs=0,playing=false;
 function mark(next){phase=next;phaseAt=performance.now();}
 function verify(a,tiles){
  const expected={worldId:physics.worldId,planHashes:[physics.plan.sourceHash],tileHashes:Object.fromEntries(tiles.map(t=>[key(t),t.sourceHash]))};
  need(a.backend==='WebGL2'&&equal(catalog(a.sourceCatalog),catalog(expected)),'Actual A02/A07 district source mismatch');
  const batches=a.batches.filter(b=>b.kind===4||pinnedRecords.has(b.origin.map(BigInt).filter((_,i)=>i!==1).map(v=>String(v/10000n)).join(',')));
  const tileHashes=Object.fromEntries(batches.filter(b=>b.kind===10).map(b=>[b.origin.filter((_,i)=>i!==1).map(v=>String(BigInt(v)/10000n)).join(','),b.sourceHash]));
  checkGpuAudit({...a,batches,meshBytes:batches.reduce((n,b)=>n+b.count*28,0),sourceCatalog:{worldId:a.worldId,planHash:physics.plan.sourceHash,tileHashes}},expectedBatches,physics,renderScene.atlas);
  return catalog(a.sourceCatalog);
 }
 async function build(feet){
  loader.update(BigInt(feet[0]),BigInt(feet[2]),2,physics.finalEpoch,1);
  const loaded=await loader.settle();need(loaded.ready&&!loaded.failures,'A01/A03 incomplete active window');
  const next=await provider.projectAdmitted(loader.tiles());
  const tiles=new Map(pinned),records=new Map(pinnedRecords);
  next.physicsTiles.forEach((t,i)=>{const k=key(t),prev=tiles.get(k);need(!prev||prev.sourceHash===t.sourceHash,'Pinned support tile changed');tiles.set(k,t);records.set(k,next.renderRecords[i]);});
  need(tiles.size<=63,'District window budget');
  const revision=++generation;
  const physicsWindow={worldId:physics.worldId,origin:physics.origin,horizontalLimit:physics.horizontalLimit,verticalLimit:physics.verticalLimit,spawn:physics.spawn,finalEpoch:physics.finalEpoch,revision,plans:[{plan:physics.plan,colliders:physics.colliders}],tiles:[...tiles.values()]};
  return {revision,physicsWindow,render:{...renderScene,records:[...plans,...records.values()]},expectedCatalog:{worldId:physics.worldId,planHashes:[physics.plan.sourceHash],tileHashes:Object.fromEntries([...tiles].map(([k,t])=>[k,t.sourceHash]))}};
 }
 async function swap(feet,initial){
  let prepared,physicsPrepared=false,rendererCommitted=false;
  try{
   mark('fetch');const next=await build(feet);
   if(closed)return null;
   busy=true;renderer.pause(true);mark('gpu-prepare');
   prepared=await renderer.prepareScene(next.render,{generation:next.revision,expectedCatalog:next.expectedCatalog});
   maxPrepareMs=Math.max(maxPrepareMs,performance.now()-phaseAt);mark('verify');const proof=verify(prepared.audit,next.physicsWindow.tiles);
   if(closed)throw Error('Closed district');
   mark('commit');let pose;
   if(initial){
    // No gameplay has begun; validate actual physics against staged readback.
    pose=sim.loadDistrict(next.physicsWindow,proof);
    renderer.commitScene(next.revision);rendererCommitted=true;
   }else{
    const before=poseKey(sim.snapshot());
    sim.prepareDistrict(next.physicsWindow,proof);physicsPrepared=true;
    sim.validateDistrict(next.revision);
    // No await/yield between renderer and physics commits.
    renderer.commitScene(next.revision);rendererCommitted=true;
    pose=sim.commitDistrict(next.revision);physicsPrepared=false;
    need(poseKey(pose)===before,'A07 continuity changed at commit');
   }
   need(sim.streamStatus().revision===next.revision,'District revision mismatch');
   center=chunk(feet);liveAudit=prepared.audit;
   proofs.push({generation:next.revision,tick:String(pose.tick),feet:pose.pose.feet.map(String),sourceCatalog:proof,gpuBytes:prepared.audit.meshBytes,batches:prepared.audit.batches,albedoSha256:prepared.audit.albedoSha256,roughnessSha256:prepared.audit.roughnessSha256});
   need(proofs.length<=4096,'District evidence budget');
   return pose;
  }catch(e){
   if(physicsPrepared)try{sim.abortDistrict(prepared.generation);}catch{}
   if(prepared&&!rendererCommitted)try{renderer.abortScene(prepared.generation);}catch{}
   error=String(e);throw e;
  }finally{busy=false;mark(error?'failed':'idle');if(playing&&!error&&!closed)renderer.pause(false);}
 }
 const first=await swap(physics.spawn,true);
 function update(feet){
  if(closed||error||working)return;
  const [x,z]=center.split(',').map(Number),fx=Number(feet[0]),fz=Number(feet[2]);
  // 004 radius-2 coverage safely permits a 12m hysteresis band. Do not
  // thrash GPU/physics when steering oscillates around a chunk edge.
  if(!sim.streamStatus().blocked&&fx>=x*10000-1200&&fx<(x+1)*10000+1200&&fz>=z*10000-1200&&fz<(z+1)*10000+1200)return;
  need(chunk(feet)!==center,'A07 blocked within admitted center');
  working=swap(feet,false).catch(e=>{error=String(e);}).finally(()=>{working=null;});
 }
 return {first,update,setPlaying(v){playing=!!v;renderer.pause(!playing||busy||!!error);},blocked:()=>busy||!!error,check(){need(!error,error);},async audit(){await working;need(!error,error);const a=await renderer.auditGpu();need(equal(catalog(a.sourceCatalog),catalog(liveAudit.sourceCatalog)),'Live GPU catalog changed outside transaction');return a;},heartbeat:()=>({phase,phaseMs:performance.now()-phaseAt,maxPrepareMs,busy,error,center,commits:proofs.length,physical:sim.streamStatus()}),stats:()=>({commits:proofs.length,proofs:structuredClone(proofs),error,busy,center,provider:provider.stats(),physical:sim.streamStatus()}),close(){closed=true;loader.dispose();world.close();}};
}
