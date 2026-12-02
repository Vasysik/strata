// Production-facing render-only material page loader. No world/geometry generation.
const ID=/^[0-9a-f]{64}$/;
const PAGE_BYTES=408*204*5, RGBA_BYTES=408*204*4, R8_BYTES=408*204;
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const hex=bytes=>Array.from(new Uint8Array(bytes),v=>v.toString(16).padStart(2,'0')).join('');
async function digest(bytes){return hex(await crypto.subtle.digest('SHA-256',bytes));}
async function exact(url,limit,expected,fetcher,exactSize=false){
 const response=await fetcher(url,{redirect:'error',cache:'no-store'});
 need(response.ok&&response.body,'Missing district material asset');
 const reader=response.body.getReader(),out=new Uint8Array(limit);
 let total=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;need(total+value.length<=limit,'Oversized district material asset');out.set(value,total);total+=value.length;}}
 finally{await reader.cancel();reader.releaseLock();}
 need(!exactSize||total===limit,'District material byte length mismatch');
 const bytes=out.slice(0,total);
 need(await digest(bytes)===expected,'District material digest mismatch');
 return bytes;
}
export async function openDistrictMaterials(url,{worldId,indexSha256,maxPages=8,fetcher=globalThis.fetch}={}){
 need(ID.test(worldId)&&ID.test(indexSha256)&&Number.isInteger(maxPages)&&maxPages>=1&&maxPages<=8,'Invalid district material trust/budget');
 const base=new URL(url,import.meta.url);
 const raw=await exact(base,1024*1024,indexSha256,fetcher);
 const index=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 need(index.schema==='strata-a06-district-v1'&&index.world===worldId&&index.profile_version===4&&index.atlas_version===3,'District catalog identity mismatch');
 need(Array.isArray(index.profiles)&&index.profiles.length>=1&&index.profiles.length<=64&&Array.isArray(index.bindings)&&index.bindings.length<=64,'District catalog count');
 const profiles=new Map(),plans=new Map();
 for(const p of index.profiles){
  need(ID.test(p.parcel)&&ID.test(p.history)&&ID.test(p.history_source)&&ID.test(p.terrain_source)&&p.world===worldId&&!profiles.has(p.parcel),'Invalid lot identity');
  need(ID.test(p.albedo_sha256)&&ID.test(p.roughness_sha256)&&p.profile_version===4&&p.atlas_version===3,'Invalid lot atlas');
  need(p.center_cm.length===2&&p.center_cm.every(Number.isSafeInteger)&&Number.isSafeInteger(p.age_years)&&p.age_years>=0&&typeof p.abandoned==='boolean','Invalid lot state');
  profiles.set(p.parcel,Object.freeze(p));
 }
 for(const p of index.bindings){
  need(ID.test(p.source_hash)&&ID.test(p.building)&&ID.test(p.parcel)&&ID.test(p.history)&&p.world===worldId&&!plans.has(p.source_hash),'Invalid plan binding');
  need(profiles.get(p.parcel)?.history===p.history,'Plan/lot lineage mismatch');
  plans.set(p.source_hash,Object.freeze(p));
 }
 const cache=new Map();
 let clock=0,loads=0,evictions=0;
 function evict(){
  if(cache.size<maxPages)return;
  const eligible=[...cache].filter(([,v])=>v.ready&&v.refs===0).sort((a,b)=>a[1].used-b[1].used);
  need(eligible.length>0,'District material page budget exhausted');
  cache.delete(eligible[0][0]);evictions++;
 }
 async function acquireLot(parcel,history){
  const profile=profiles.get(parcel);
  need(profile?.history===history,'Unknown district lot or history mismatch');
  let entry=cache.get(parcel);
  if(!entry){
   evict();
   entry={refs:0,ready:false,used:++clock,promise:null};
   cache.set(parcel,entry);loads++;
   const folder=new URL('profiles/'+parcel+'/',base);
   entry.promise=Promise.all([
    exact(new URL('albedo.rgba',folder),RGBA_BYTES,profile.albedo_sha256,fetcher,true),
    exact(new URL('roughness.r8',folder),R8_BYTES,profile.roughness_sha256,fetcher,true)
   ]).then(([albedo,roughness])=>{
    for(let i=3;i<albedo.length;i+=4)need(albedo[i]===255,'District albedo alpha mismatch');
    entry.ready=true;
    return {albedo,roughness};
   }).catch(err=>{cache.delete(parcel);throw err;});
  }
  entry.refs++;entry.used=++clock;
  let buffers;
  try{buffers=await entry.promise;}catch(err){entry.refs--;throw err;}
  let released=false;
  // Buffers borrowed read-only until release; renderer owns its GPU copy.
  return {profile,albedo:buffers.albedo,roughness:buffers.roughness,
   release(){if(!released){released=true;entry.refs--;entry.used=++clock;}}};
 }
 async function acquireForPlan({worldId:world,sourceHash,parcel,history}){
  const plan=plans.get(sourceHash);
  need(world===worldId&&plan?.parcel===parcel&&plan.history===history,'Unknown or mismatched district BuildingPlan');
  const page=await acquireLot(parcel,history);
  return {...page,plan,atlas:{worldId,sourceHash,albedo:page.albedo,roughness:page.roughness,row:2,
    albedoSha256:page.profile.albedo_sha256,roughnessSha256:page.profile.roughness_sha256}};
 }
 return {worldId,profileIds:()=>[...profiles.keys()],profile:parcel=>profiles.get(parcel)??null,
   acquireLot,acquireForPlan,stats:()=>({pages:cache.size,ready:[...cache.values()].filter(x=>x.ready).length,
    leased:[...cache.values()].filter(x=>x.refs>0).length,byteBudget:maxPages*PAGE_BYTES,
    reservedBytes:cache.size*PAGE_BYTES,loads,evictions})};
}
