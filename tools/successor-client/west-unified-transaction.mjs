// Same controller stays sealed across source windows and between qualified Door states.
export function createUnifiedDoors({physics,renderer,active,replace,revision,build,audit,
    select,pauseMotion,resumeMotion,pauseDraw,resumeDraw,dispose,failClosed}){
 const read=physics.read, fields=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,23];
 const snapshot=()=>fields.map(read), same=(a,b)=>a.every((v,i)=>Object.is(v,b[i]));
 const need=(v,m)=>{if(!v)throw Error(m)};
 const step=(n,r)=>need(physics[n](r)===0,'AGW1 door '+n+' rejected');
 let nonce=0,working=false;
 return Object.freeze({get busy(){return working},async toggle(){
  if(working||dispose())return false;
  const tag=select();if(![1,2].includes(tag)||read(tag===1?22:21)!==1)return false;
  const prior=active(),before=snapshot(),desired=3-read(tag===1?12:14),rev=revision(),issued=++nonce;
  need(prior&&[1,2].includes(desired)&&read(4)===prior.revision&&rev<=0xffffffff&&issued<=0xffffffff,'AGW1 door exact current pose and state');
  let prepared=false,a07Pending=false,gpuPrepared=false,gpuPending=false,physicsSealed=false,pausedDraw=false,broken=false;
  working=true;
  try{
   if(physics.door_prepare(rev,issued,tag,desired)!==0)return false;
   prepared=true;pauseMotion();
   const next=await build(prior,rev,tag,desired);
   need(!dispose()&&next.revision===rev&&next.west===prior.west&&active()===prior&&same(before,snapshot()),'AGW1 door candidate escaped old pose');
   const candidate=await renderer.prepareScene(next.spec,{generation:rev,expectedCatalog:next.catalog,expectedNearCatalog:next.catalog,signal:next.signal});
   gpuPrepared=true;audit(next,candidate.audit,tag,desired);
   need(!dispose()&&active()===prior&&same(before,snapshot()),'AGW1 current GPU and body changed asynchronously');
   pauseDraw();pausedDraw=true;
   step('validate',rev);step('commit',rev);prepared=false;a07Pending=true;
   need(same(before,snapshot()),'AGW1 provisional door visible early');
   renderer.commitSceneRetainingPrevious(rev);gpuPrepared=false;gpuPending=true;
   step('seal',rev);a07Pending=false;physicsSealed=true;
   const expected=before.slice();expected[4]=rev;expected[tag===1?12:14]=desired;expected[15]=issued;expected[19]=tag;
   const after=snapshot();need(same(after,expected),'AGW1 door changed other source, pose, latch or counter');
   renderer.sealRetainedScene(rev);gpuPending=false;
   replace(next,{tag,nonce:issued,to:desired,pose:after.slice(0,4)});
   return true;
  }catch(e){
   let rollbackError=null;
   const undo=f=>{try{f()}catch(e){rollbackError??=e}};
   if(!physicsSealed){
    if(gpuPending)undo(()=>renderer.rollbackRetainedScene(rev));else if(gpuPrepared)undo(()=>renderer.abortScene(rev));
    if(a07Pending)undo(()=>step('rollback',rev));else if(prepared)undo(()=>step('abort',rev));
    if(!dispose())undo(()=>need(active()===prior&&same(before,snapshot()),'AGW1 prior switch did not restore'));
   }
   if(physicsSealed||rollbackError){broken=true;failClosed(rollbackError??e);throw rollbackError??e}
   if(dispose())return false;
   throw e;
  }finally{
   working=false;
   if(!broken&&!dispose()){if(pausedDraw)resumeDraw();resumeMotion()}
  }
 }});
}
