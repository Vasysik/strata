// Single A10 transactional coordinator for DEV-CITY-v1 actual working sets.
// The producer owns bytes/closure; A02 and A07 own geometry/physics.
const need=(v,m)=>{if(!v)throw Error(m);};
const poseKey=s=>JSON.stringify({tick:String(s.tick),feet:s.pose.feet.map(String),eye:s.eye,velocity:s.pose.velocity,stance:s.pose.stance,yaw:s.pose.yaw,pitch:s.pose.pitch,recoveries:String(s.recoveries),droppedEvents:String(s.droppedEvents)});
export async function createDistrictStream({renderer,sim,source,initial}){
 let active=initial,generation=initial.revision,working=null,busy=false,error=null,closed=false,playing=false,phase='initial',phaseAt=performance.now(),maxPrepareMs=0,proofs=[];
 const mark=p=>{phase=p;phaseAt=performance.now();};
 const firstAudit=await renderer.auditGpu();
 const first=sim.loadDistrict(initial.physics,await source.verifyAudit(firstAudit,initial));
 need(first.pose&&first.recoveries===0n&&first.droppedEvents===0n,'Initial physical state');
 function record(a,w,p){proofs.push({generation:w.revision,tick:String(p.tick),feet:p.pose.feet.map(String),catalog:a.nearSourceCatalog,fullCatalog:a.sourceCatalog,batches:a.batches,materials:a.materialPages,gpuBytes:a.meshBytes,transport:w.expectedTransport?.map(t=>({sourceHash:t.hash,parts:t.parts,terrainHash:t.terrainHash}))??[]});need(proofs.length<=4096,'Evidence budget');}
 record(firstAudit,initial,first);mark('idle');renderer.pause(true);
 function setPlaying(v){playing=!!v;renderer.pause(!playing||busy||!!error);}
 async function swap(feet){
  let prepared,physicsPrepared=false,committed=false;
  const revision=++generation; // never reuse a burned preparation generation
  try{
   mark('fetch');const next=await source.build(feet,revision,active);
   if(closed)return;
   if(next.key===active.key)return;
   busy=true;renderer.pause(true);mark('gpu-prepare');
   prepared=await renderer.prepareScene(next.render,{generation:revision,expectedCatalog:next.fullCatalog,expectedNearCatalog:next.nearCatalog});
   maxPrepareMs=Math.max(maxPrepareMs,performance.now()-phaseAt);mark('verify');
   const catalog=await source.verifyAudit(prepared.audit,next);
   if(closed)throw Error('Closed district');
   const before=poseKey(sim.snapshot());
   // Both prepare and validate happen while physical ticks are suspended.
   sim.prepareDistrict(next.physics,catalog);physicsPrepared=true;
   sim.validateDistrict(revision);mark('commit');
   renderer.commitScene(revision);committed=true;
   const p=sim.commitDistrict(revision);physicsPrepared=false;
   need(sim.streamStatus().revision===revision&&poseKey(p)===before,'Physical continuity changed');
   active=next;record(prepared.audit,next,p);
  }catch(e){
   if(physicsPrepared)try{sim.abortDistrict(revision);}catch{}
   if(prepared&&!committed)try{renderer.abortScene(revision);}catch{}
   error=String(e);throw e;
  }finally{busy=false;mark(error?'failed':'idle');if(playing&&!error&&!closed)renderer.pause(false);}
 }
 function update(feet){
  if(closed||error||working)return;
  if(source.windowKey(feet,active)===active.key){
   if(sim.streamStatus().blocked){error='A07 blocked inside complete admitted window';renderer.pause(true);}
   return;
  }
  working=swap(feet).catch(e=>{error=String(e);}).finally(()=>{working=null;});
 }
 return {first,setPlaying,update,check(){need(!error,error);},blocked:()=>busy||!!error,active:()=>active,async audit(){await working;need(!error,error);const a=await renderer.auditGpu();await source.verifyAudit(a,active);return a;},heartbeat:()=>({phase,phaseMs:performance.now()-phaseAt,maxPrepareMs,busy,error,commits:proofs.length,physical:sim.streamStatus()}),stats:()=>({commits:proofs.length,proofs:structuredClone(proofs),error,busy,window:active.key,provider:source.stats(),physical:sim.streamStatus()}),close(){closed=true;renderer.pause(true);source.close();}};
}
