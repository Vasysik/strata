// Real packaged plan, actual A01 WASM, original and revised loaders.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {performance} from 'node:perf_hooks';
const root=pathToFileURL(resolve(process.argv[2])+'/');
const patched=pathToFileURL(resolve(process.argv[3]));
const json=async n=>JSON.parse(await readFile(new URL(n,root),'utf8'));
const bytes=async n=>new Uint8Array(await readFile(new URL(n,root)));
const hash=b=>createHash('sha256').update(b).digest('hex');
const catalog=await json('city-catalog.json');
const parcel=Object.keys(catalog.plans).sort((a,b)=>catalog.plans[b].colliders.length-catalog.plans[a].colliders.length)[0];
const {openDevelopmentArchitecture}=await import(new URL('render/development.mjs',root));
const wasm=await bytes('terrain/strata_web.wasm'),context=await bytes('context.bin');
const result={parcel,colliders:catalog.plans[parcel].colliders.length};
let baseline;
for(const [name,url] of [['original',new URL('architecture-assets.mjs',root)],['revised',patched]]){
 const plans=structuredClone(catalog.plans);
 const codec=await openDevelopmentArchitecture(wasm,{context,contextId:catalog.contextId});
 const {openArchitectureAssets}=await import(url);
 let calls=0;
 const counted={...codec,verifyCollider(...args){calls++;return codec.verifyCollider(...args)}};
 const readAsset=async(path,max,expected)=>{const b=await bytes(path);assert(b.length<=max&&hash(b)===expected);return b;};
 const loader=openArchitectureAssets({contextId:catalog.contextId,plans,codec:counted,readAsset,maxBytes:16*1024*1024,maxPlans:12});
 let last=performance.now(),maxGap=0;
 const timer=setInterval(()=>{const t=performance.now();maxGap=Math.max(maxGap,t-last);last=t;},1);
 const start=performance.now();const a=await loader.load(parcel,'complete');const cold=performance.now()-start;
 await new Promise(r=>setTimeout(r,0));clearInterval(timer);
 const firstCalls=calls;assert.equal(firstCalls,result.colliders);
 const digest=a=>[hash(a.plan),...a.meshes.map(m=>hash(m.bytes)),...a.colliders.map(c=>hash(c.bytes))];
 const proof=digest(a);
 if(name==='original')baseline=proof;else assert.deepEqual(proof,baseline);
 a.plan[0]^=255;a.meshes[0].bytes[0]^=255;a.colliders[0].bytes[0]^=255;
 const warmStart=performance.now(),b=await loader.load(parcel,'complete'),warm=performance.now()-warmStart;
 assert.deepEqual(digest(b),proof);
 const warmCalls=calls-firstCalls;
 if(name==='revised'){
  assert.equal(warmCalls,0);
  plans[parcel].colliders[0].hash='0'.repeat(64);
  await assert.rejects(loader.load(parcel,'complete'),/rejected/i);
 }
 result[name]={coldMs:cold,maxEventLoopGapMs:maxGap,warmMs:warm,coldColliderChecks:firstCalls,warmColliderChecks:warmCalls,returnedBytesIdentical:true};
 loader.close();codec.close();
}
console.log(JSON.stringify(result,null,2));
