"""Preserve all source records; cooperatively validate private immutable cache entries."""
from pathlib import Path

def patch_runtime(site):
    p=Path(site)/'architecture-assets.mjs'
    s=p.read_text()
    def replace(old,new):
        nonlocal s
        assert s.count(old)==1,old
        s=s.replace(old,new)
    replace('const MAX_RECORD=8*1024*1024;', '''const MAX_RECORD=8*1024*1024;
// Yield between exact codec calls, not inside a WASM call. Cache holds only
// private, admitted bytes; returned arrays are always copies.
const yieldTask=()=>globalThis.scheduler?.yield?globalThis.scheduler.yield():new Promise(resolve=>setTimeout(resolve,0));''')
    replace('const previous=cache.get(parcel),complete=mode==="complete";', '''const cached=cache.get(parcel),complete=mode==="complete";
   const identity=JSON.stringify([p.contextId,p.sourceHash,p.planSha256,p.planLength,p.meshes,p.colliders,p.colliderLength,p.colliderSha256]);
   const previous=cached?.identity===identity?cached:null;
   let deadline=performance.now()+8;
   async function checkpoint(){
    if(performance.now()>=deadline){await yieldTask();need(!closed,"Closed during acquisition");deadline=performance.now()+8;}
   }''')
    replace('codec.verifyPlan(p.sourceHash,raw);','if(!previous){codec.verifyPlan(p.sourceHash,raw);await checkpoint();}')
    replace('if(!b){b=await fetchRecord(prefix+m.file,m.length,m.rawSha256);if(m.part==="interior")interiorReads++;}\n    codec.verifyMesh(m.hash,raw,b);meshes.set(m.hash,b);','if(!b){b=await fetchRecord(prefix+m.file,m.length,m.rawSha256);if(m.part==="interior")interiorReads++;codec.verifyMesh(m.hash,raw,b);await checkpoint();}\n    meshes.set(m.hash,b);')
    replace('for(const c of p.colliders)codec.verifyCollider(c.hash,raw,pack.subarray(c.offset,c.offset+c.length));','if(!previous?.pack){for(const c of p.colliders){codec.verifyCollider(c.hash,raw,pack.subarray(c.offset,c.offset+c.length));await checkpoint();}}')
    replace('if(previous){cache.delete(parcel);resident-=previous.size;}','if(cached){cache.delete(parcel);resident-=cached.size;}')
    replace('cache.set(parcel,{raw,meshes,pack,size});','cache.set(parcel,{raw,meshes,pack,size,identity});')
    p.write_text(s)
