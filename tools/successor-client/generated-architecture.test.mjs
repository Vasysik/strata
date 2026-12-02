// Real packaged records and real A01 WASM; frozen legacy data is regression-only.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {openGeneratedArchitecture} from './generated-architecture.mjs';
const root=pathToFileURL(resolve(process.argv[2])+'/');
const bytes=async n=>new Uint8Array(await readFile(new URL(n,root)));
const hash=b=>createHash('sha256').update(b).digest('hex');
const buildBytes=await bytes('build.json');
assert.equal(hash(buildBytes),'4c302e402912a3c95961c58a38ffd9c741049be7e17699200b4bd93cdbd4e6fb',
 'Pinned legacy regression only');
const build=JSON.parse(new TextDecoder().decode(buildBytes));
const catBytes=await bytes('city-catalog.json');assert.equal(hash(catBytes),build.assets['city-catalog.json']);
const catalog=JSON.parse(new TextDecoder().decode(catBytes));
const readAsset=async n=>{const b=await bytes(n);assert.equal(hash(b),build.assets[n]);return b;};
const contextId=catalog.contextId,natureContextId=catalog.sourceWorld,planningContextId=catalog.citySha256;
const {openDevelopmentArchitecture}=await import(new URL('render/development.mjs',root));
const {openArchitectureAssets}=await import(new URL('architecture-assets.mjs',root));
const codec=await openDevelopmentArchitecture(await readAsset('terrain/strata_web.wasm'),
 {context:await readAsset('context.bin'),contextId});
const [parcel,other]=Object.keys(catalog.plans).sort((a,b)=>catalog.plans[b].colliders.length-catalog.plans[a].colliders.length);
const reads=[];let mismatch=false,tamper=false;
const resolveGeneratedParcel=async req=>{
 const p=catalog.plans[req.parcel];
 return {contextId,natureContextId,planningContextId:mismatch?'0'.repeat(64):planningContextId,
  parcel:req.parcel,descriptor:p,async readRecord(file,{signal,length,sha256}){
   signal.throwIfAborted();reads.push({parcel:req.parcel,mode:req.mode,file});
   const b=await readAsset('city-buildings/'+req.parcel+'/'+file);
   assert.equal(b.length,length);assert.equal(hash(b),sha256);
   if(tamper)b[0]^=255;
   return b;
  }};
};
const opts={openArchitectureAssets,codec,contextId,natureContextId,planningContextId,resolveGeneratedParcel,
 expectedPlanHash:async p=>catalog.plans[p]?.sourceHash};
const provider=openGeneratedArchitecture(opts);
const far=await provider.load(parcel,'exterior');
assert(far.meshes.length>0&&far.meshes.every(m=>m.part==='exterior')&&!far.colliders.length);
assert(reads.length>1&&reads.every(r=>r.mode==='exterior'&&r.file!=='colliders.pack'&&!r.file.startsWith('interior')));
const near=await provider.load(parcel,'complete');
assert.equal(near.sourceHash,far.sourceHash);
assert.equal(hash(near.plan),hash(far.plan));
assert.deepEqual(near.meshes.filter(m=>m.part==='exterior').map(m=>hash(m.bytes)),far.meshes.map(m=>hash(m.bytes)));
assert.equal(near.colliders.length,catalog.plans[parcel].colliders.length);
assert(reads.some(r=>r.file==='colliders.pack')&&reads.some(r=>r.file.startsWith('interior')));
const good=hash(near.plan);near.plan[0]^=255;
assert.equal(hash((await provider.load(parcel,'complete')).plan),good,'Cache bytes private');
mismatch=true;await assert.rejects(provider.load(other,'exterior'),/Wrong successor source or parcel/);mismatch=false;
tamper=true;await assert.rejects(provider.load(other,'exterior'),/Asset digest/);tamper=false;
await provider.load(other,'exterior');
const ctr=new AbortController();ctr.abort('obsolete');
await assert.rejects(provider.load(other,'complete',{signal:ctr.signal}),r=>r==='obsolete');
const measured=provider.stats();
provider.close();await assert.rejects(provider.load(parcel,'complete'),e=>e.name==='AbortError');
codec.close();
console.log(JSON.stringify({stage:'frozen legacy data regression; not successor gameplay',
 actualCodec:true,farOnly:true,nearColliderCount:near.colliders.length,bytesEqualAcrossLanes:true,
 cacheImmutable:true,staleContextRejected:true,tamperedRecordRejected:true,abortRejected:true,reads:reads.length,measured},null,2));
