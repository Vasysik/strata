// Call only from the admitted AGD5 shared S1 player. Rendering and physics stay
// on the old sealed revision during all async A02 preparation and readback.
export function createPairedDoor({physics,renderer,active,replace,reserveRevision,build,audit,
    eligible,pauseMotion,resumeMotion,pauseDraw=()=>{},resumeDraw=()=>{},isDisposed,failClosed}) {
 let busy=false,issuedNonce=0;
 const read=physics.read;
 const fields=[0,1,2,3,4,5,6,9,12,13,14,15,16];
 const snapshot=()=>fields.map(read);
 const same=(a,b)=>a.length===b.length&&a.every((v,i)=>Object.is(v,b[i]));
 const need=(ok,m)=>{if(!ok)throw Error(m);};
 const cmd=(name,rev)=>need(physics[name](rev)===0,'AGD5 '+name+' rejected');
 return Object.freeze({
  get busy(){return busy},
  async toggle(){
   if(busy||isDisposed()||!eligible()||read(15)!==1||read(17)!==1)return false;
   const prior=active(),before=snapshot(),prevVariant=read(16),desired=3-prevVariant;
   need(prior&&[1,2].includes(prevVariant)&&read(12)===prevVariant&&read(4)===prior.revision,'AGD5 requires one sealed revision');
   const rev=reserveRevision(),nonce=++issuedNonce;
   need(Number.isInteger(rev)&&rev>prior.revision&&rev<=0xffffffff&&nonce<=0xffffffff,'AGD5 exhausted revision range');
   let prepared=false,a07Pending=false,gpuPrepared=false,gpuPending=false,a07Sealed=false,blocked=false,drawingPaused=false;
   busy=true;
   try{
    if(physics.door_prepare(rev,nonce,desired)!==0)return false; // authoritative exact swing/reach/pose check
    prepared=true;pauseMotion();
    const next=await build(prior,rev,desired);
    need(!isDisposed()&&next.revision===rev&&next.west===prior.west&&active()===prior&&same(before,snapshot()),'AGD5 unsealed source/pose mismatch');
    const candidate=await renderer.prepareScene(next.spec,{generation:rev,expectedCatalog:next.catalog,
      expectedNearCatalog:next.catalog,signal:next.signal});
    gpuPrepared=true;
    audit(next,candidate.audit,{desired,nonce});
    need(!isDisposed()&&active()===prior&&same(before,snapshot()),'AGD5 old pose/visual changed during GPU audit');
    pauseDraw();drawingPaused=true;
    cmd('validate',rev);cmd('commit',rev);prepared=false;a07Pending=true;
    need(same(before,snapshot()),'AGD5 provisional physics escaped old scene');
    renderer.commitSceneRetainingPrevious(rev);gpuPrepared=false;gpuPending=true;
    // A single synchronous commit section. No asynchronous task may draw here.
    cmd('seal',rev);a07Pending=false;a07Sealed=true;
    const after=snapshot();
    const expected=before.slice();
    expected[4]=rev;expected[8]=desired;expected[10]=nonce;expected[12]=desired;
    need(same(after,expected),'AGD5 seal did not preserve source-bound player or exact leaf');
    renderer.sealRetainedScene(rev);gpuPending=false;
    replace(next,{nonce,from:prevVariant,to:desired,pose:after.slice(0,4)});
    return true;
   }catch(error){
    let rollbackError=null;
    const undo=f=>{try{f()}catch(e){rollbackError??=e}};
    if(!a07Sealed){
      if(gpuPending)undo(()=>renderer.rollbackRetainedScene(rev));
      else if(gpuPrepared)undo(()=>renderer.abortScene(rev));
      if(a07Pending)undo(()=>cmd('rollback',rev));
      else if(prepared)undo(()=>cmd('abort',rev));
      if(!isDisposed())undo(()=>need(active()===prior&&same(before,snapshot()),'AGD5 rollback did not restore paired old player'));
    }
    if(a07Sealed||rollbackError){
      blocked=true;failClosed(rollbackError??error);throw rollbackError??error;
    }
    if(isDisposed())return false;
    throw error;
   }finally{
    busy=false;
    if(!blocked&&!isDisposed()){if(drawingPaused)resumeDraw();resumeMotion();}
   }
  }
 });
}
