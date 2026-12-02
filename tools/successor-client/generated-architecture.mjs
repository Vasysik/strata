// Browser-side A10 adapter. Generation, source-bound cataloguing and byte production
// are injected by the actual successor producer; this module never makes geometry.
const need=(v,m)=>{if(!v)throw Error(m);};
const id=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const recordName=/^(plan\.dev|colliders\.pack|(exterior|interior)--?\d+--?\d+\.dev)$/;
const root='./generated-architecture/';

export function openGeneratedArchitecture({
 openArchitectureAssets,codec,contextId,natureContextId,planningContextId,
 expectedPlanHash,resolveGeneratedParcel,maxPending=8
}){
 need(typeof openArchitectureAssets==='function'&&typeof expectedPlanHash==='function'&&
  typeof resolveGeneratedParcel==='function','Missing verified successor producer');
 need([contextId,natureContextId,planningContextId].every(id)&&
  codec?.contextId===contextId&&codec.canonicalWorld===false,'Explicit successor development context required');
 need(Number.isInteger(maxPending)&&maxPending>0&&maxPending<=32,'Generated acquisition queue bound');
 const session=new AbortController();
 let pending=0;
 function lane(mode,maxBytes,maxPlans){
  const plans=Object.create(null);
  let current=null,tail=Promise.resolve();
  const assets=openArchitectureAssets({contextId,plans,codec,base:root,maxBytes,maxPlans,
   async readAsset(path,length,hash){
    need(current&&typeof path==='string'&&path.startsWith(root+current.parcel+'/'),'Generated asset path escaped acquisition');
    const file=path.slice((root+current.parcel+'/').length);
    need(recordName.test(file),'Generated asset filename');
    current.signal.throwIfAborted();
    const bytes=await current.readRecord(file,{length,sha256:hash,signal:current.signal});
    current.signal.throwIfAborted();
    need(bytes instanceof Uint8Array&&bytes.length===length,'Generated record byte length');
    return bytes;
   }
  });
  async function run(parcel,signal){
   signal.throwIfAborted();
   const expected=await expectedPlanHash(parcel,{signal});
   signal.throwIfAborted();
   need(id(expected),'Parcel absent from admitted successor index');
   const produced=await resolveGeneratedParcel({contextId,natureContextId,planningContextId,parcel,mode,signal});
   signal.throwIfAborted();
   need(produced?.contextId===contextId&&produced.natureContextId===natureContextId&&
    produced.planningContextId===planningContextId&&produced.parcel===parcel&&
    typeof produced.readRecord==='function','Wrong successor source or parcel');
   const d=produced.descriptor;
   need(d?.parcel===parcel&&d.contextId===contextId&&d.sourceHash===expected&&
    Array.isArray(d.meshes)&&d.meshes.length<=96&&
    Array.isArray(d.colliders)&&d.colliders.length<=65536,'Generated plan differs from admitted source');
   // Copy only fields consumed by A05. Room/program metadata stays with the verified planner.
   plans[parcel]=structuredClone({
    parcel:d.parcel,contextId:d.contextId,sourceHash:d.sourceHash,planSha256:d.planSha256,
    planLength:d.planLength,colliderLength:d.colliderLength,colliderSha256:d.colliderSha256,
    meshes:d.meshes.map(({hash,rawSha256,file,length,part})=>({hash,rawSha256,file,length,part})),
    colliders:d.colliders.map(({hash,offset,length})=>({hash,offset,length}))
   });
   current={parcel,signal,readRecord:produced.readRecord.bind(produced)};
   try{
    // A05 validates raw bytes, validates exact DEV plan/mesh/colliders through A01,
    // and guarantees a private bounded admitted cache. The mode binds scope:
    // exterior excludes collider/interior reads; complete owns the physical input.
    const result=await assets.load(parcel,mode);
    signal.throwIfAborted();
    need(result.contextId===contextId&&result.sourceHash===expected&&result.parcel===parcel&&result.mode===mode,
      'Misbound generated A05 acquisition');
    if(mode==='exterior')need(result.colliders.length===0&&result.meshes.every(m=>m.part==='exterior'),'Far architecture acquired near payload');
    return result;
   }finally{current=null;delete plans[parcel];}
  }
  return {
   load(parcel,signal){
    const job=tail.then(()=>run(parcel,signal));
    tail=job.catch(()=>{});
    return job;
   },
   stats:assets.stats,close:assets.close
  };
 }
 const far=lane('exterior',4*1024*1024,8),near=lane('complete',16*1024*1024,12);
 return Object.freeze({
  async load(parcel,mode,{signal}={}){
   need((mode==='exterior'||mode==='complete')&&id(parcel),'Invalid generated acquisition request');
   const scope=signal?AbortSignal.any([signal,session.signal]):session.signal;
   scope.throwIfAborted();need(pending<maxPending,'Generated acquisition backpressure');
   pending++;
   try{return await (mode==='exterior'?far:near).load(parcel,scope);}
   finally{pending--;}
  },
  stats(){return {pending,far:far.stats(),near:near.stats()};},
  close(){session.abort();far.close();near.close();}
 });
}
