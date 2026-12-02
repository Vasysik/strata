// Call only from the admitted HEN3 shared S1 player. Rendering and physics stay
// on the old sealed revision during all async A02 preparation and readback.
export function createPairedFront({physics,renderer,active,replace,reserveRevision,build,audit,
    eligible,pauseMotion,resumeMotion,pauseDraw=()=>{},resumeDraw=()=>{},isDisposed,failClosed}) {
 let busy=false,issuedNonce=0;
 const read=physics.read;
 const fields=[0,1,2,3,4,5,6,8,9,10,11,12,13,14,15,16,17,22];
 const snapshot=()=>fields.map(read);
 const same=(a,b)=>a.length===b.length&&a.every((v,i)=>Object.is(v,b[i]));
 const need=(ok,m)=>{if(!ok)throw Error(m);};
 const cmd=(name,rev)=>need(physics[name](rev)===0,'HEN3 '+name+' rejected');
 return Object.freeze({
  get busy(){return busy},
  async toggle(){
   if(busy||isDisposed()||!eligible()||read(15)!==16||read(18)!==1)return false;
   const prior=active(),before=snapshot(),prevVariant=read(12),desired=3-prevVariant;
   need(prior&&[1,2].includes(prevVariant)&&read(12)===prevVariant&&read(4)===prior.revision,'HEN3 requires one sealed revision');
   const rev=reserveRevision(),nonce=++issuedNonce;
   need(Number.isInteger(rev)&&rev>prior.revision&&rev<=0xffffffff&&nonce<=0xffffffff,'HEN3 exhausted revision range');
   let prepared=false,a07Pending=false,gpuPrepared=false,gpuPending=false,a07Sealed=false,blocked=false,drawingPaused=false;
   busy=true;
   try{
    if(physics.door_prepare(rev,nonce,desired)!==0)return false; // authoritative exact swing/reach/pose check
    prepared=true;pauseMotion();
    const next=await build(prior,rev,desired);
    need(!isDisposed()&&next.revision===rev&&next.west===prior.west&&active()===prior&&same(before,snapshot()),'HEN3 unsealed source/pose mismatch');
    const candidate=await renderer.prepareScene(next.spec,{generation:rev,expectedCatalog:next.catalog,
      expectedNearCatalog:next.catalog,signal:next.signal});
    gpuPrepared=true;
    audit(next,candidate.audit,{desired,nonce});
    need(!isDisposed()&&active()===prior&&same(before,snapshot()),'HEN3 old pose/visual changed during GPU audit');
    pauseDraw();drawingPaused=true;
    cmd('validate',rev);cmd('commit',rev);prepared=false;a07Pending=true;
    need(same(before,snapshot()),'HEN3 provisional physics escaped old scene');
    renderer.commitSceneRetainingPrevious(rev);gpuPrepared=false;gpuPending=true;
    // A single synchronous commit section. No asynchronous task may draw here.
    cmd('seal',rev);a07Pending=false;a07Sealed=true;
    const after=snapshot();
    const expected=before.slice();
    expected[4]=rev;expected[11]=desired;expected[16]=nonce;
    need(same(after,expected),'HEN3 seal did not preserve source-bound player or exact leaf');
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
      if(!isDisposed())undo(()=>need(active()===prior&&same(before,snapshot()),'HEN3 rollback did not restore paired old player'));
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
