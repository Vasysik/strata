// A05 demand-driven asset admission. No spatial scheduler, GPU renderer,
// physics or world selection; A10 owns near/far closure and atomic commit.
const need=(v,m)=>{if(!v)throw Error(m);};
const id=s=>typeof s==="string"&&/^[0-9a-f]{64}$/.test(s);
const positive=n=>Number.isSafeInteger(n)&&n>0;
const digest=async b=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",b)),x=>x.toString(16).padStart(2,"0")).join("");
const copy=b=>new Uint8Array(b);
const MAX_RECORD=8*1024*1024;
export function openArchitectureAssets({contextId,plans,codec,readAsset,base="./city-buildings/",maxBytes=4*1024*1024,maxPlans=8}){
 need(id(contextId)&&codec.contextId===contextId&&codec.canonicalWorld===false,"Explicit DEV context required");
 need(positive(maxBytes)&&maxBytes<=32*1024*1024&&positive(maxPlans)&&maxPlans<=64,"Asset cache bounds");
 need(typeof readAsset==="function"&&plans&&Object.keys(plans).length<=4096,"Asset catalog");
 const cache=new Map();let resident=0,peak=0,closed=false,busy=false,reads=0,bytesRead=0,evictions=0,interiorReads=0;
 function remove(parcel){
  const v=cache.get(parcel);if(!v)return;
  resident-=v.size;cache.delete(parcel);evictions++;
 }
 async function fetchRecord(path,n,h){
  need(positive(n)&&n<=MAX_RECORD&&id(h),"Invalid bounded asset descriptor");
  const raw=await readAsset(path,n,h);
  need(!closed&&raw instanceof Uint8Array&&raw.length===n&&await digest(raw)===h,"Asset digest/length or session mismatch");
  reads++;bytesRead+=n;return copy(raw);
 }
 function validate(parcel,p){
  need(id(parcel)&&p&&p.parcel===parcel&&p.contextId===contextId&&id(p.sourceHash)&&id(p.planSha256)&&positive(p.planLength),"Foreign or missing plan");
  need(Array.isArray(p.meshes)&&p.meshes.length>0&&p.meshes.length<=96&&Array.isArray(p.colliders)&&p.colliders.length<=65536,"Plan record inventory");
  const seen=new Set(),files=new Set();
  for(const m of p.meshes){
   need((m.part==="interior"||m.part==="exterior")&&id(m.hash)&&id(m.rawSha256)&&positive(m.length)&&typeof m.file==="string"&&/^(exterior|interior)--?\d+--?\d+\.dev$/.test(m.file)&&!seen.has(m.hash)&&!files.has(m.file),"Invalid mesh inventory");
   seen.add(m.hash);files.add(m.file);
  }
  need(p.meshes.some(m=>m.part==="exterior"),"Missing exterior");
  let offset=0;seen.clear();
  for(const c of p.colliders){need(c.offset===offset&&positive(c.length)&&id(c.hash)&&!seen.has(c.hash),"Collider pack inventory");offset+=c.length;seen.add(c.hash);}
  need(positive(p.colliderLength)&&p.colliderLength===offset&&id(p.colliderSha256),"Collider pack size");
 }
 async function load(parcel,mode){
  need(!closed&&!busy,"Closed or concurrent architecture acquisition");need(mode==="exterior"||mode==="complete","Unknown acquisition mode");
  const p=plans[parcel];validate(parcel,p);busy=true;
  try{
   const previous=cache.get(parcel),complete=mode==="complete";
   const wanted=p.meshes.filter(m=>complete||m.part==="exterior");
   const size=p.planLength+wanted.reduce((n,m)=>n+m.length,0)+(complete?p.colliderLength:0);
   need(size<=maxBytes,"Single plan exceeds asset cache budget");
   // Evict before I/O, not after exceeding the configured resident budget.
   // Detach the prior value; promotion reuses already admitted exterior bytes.
   if(previous){cache.delete(parcel);resident-=previous.size;}
   while(cache.size>=maxPlans||resident+size>maxBytes)remove(cache.keys().next().value);
   const prefix=base+parcel+"/";
   const raw=previous?.raw??await fetchRecord(prefix+"plan.dev",p.planLength,p.planSha256);
   codec.verifyPlan(p.sourceHash,raw);
   const meshes=new Map();
   for(const m of wanted){
    let b=previous?.meshes.get(m.hash);
    if(!b){b=await fetchRecord(prefix+m.file,m.length,m.rawSha256);if(m.part==="interior")interiorReads++;}
    codec.verifyMesh(m.hash,raw,b);meshes.set(m.hash,b);
   }
   let pack=null;
   if(complete){
    pack=previous?.pack??await fetchRecord(prefix+"colliders.pack",p.colliderLength,p.colliderSha256);
    for(const c of p.colliders)codec.verifyCollider(c.hash,raw,pack.subarray(c.offset,c.offset+c.length));
   }
   need(!closed,"Closed during acquisition");
   cache.set(parcel,{raw,meshes,pack,size});resident+=size;peak=Math.max(peak,resident);
   // No borrowed mutable views into the cache. A10 owns the returned
   // candidate until its renderer/physics transaction commits or aborts.
   return {contextId,parcel,sourceHash:p.sourceHash,mode,plan:copy(raw),
     meshes:wanted.map(m=>({...m,bytes:copy(meshes.get(m.hash))})),
     colliders:complete?p.colliders.map(c=>({hash:c.hash,bytes:copy(pack.subarray(c.offset,c.offset+c.length))})):[]};
  }finally{busy=false;}
 }
 return Object.freeze({load,evict(parcel){need(!busy,"Acquisition in progress");remove(parcel);},
  stats:()=>({residentBytes:resident,peakBytes:peak,residentPlans:cache.size,reads,bytesRead,interiorReads,evictions,maxBytes,maxPlans}),
  close(){closed=true;cache.clear();resident=0;}});
}
