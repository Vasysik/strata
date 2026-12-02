// Local TCP, real generator and pins, real browser-entry JS, DOM shim for missing admission.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const stage=pathToFileURL(resolve(process.argv[2])+'/');
const site=new URL(process.argv[3]);
const {rawPins}=await import(new URL('successor-entry-pins.mjs',stage));
const {openRawDevelopmentProducer}=await import(new URL('raw-development-producer.mjs',stage));
const {prepareSuccessorEntry}=await import(new URL('successor-entry.mjs',stage));
assert.equal(rawPins.archiveSha256,'1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17');
assert.equal(rawPins.assignmentSha256,'941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63');
assert.equal(rawPins.planningContextId,'93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0');
assert.equal(rawPins.natureSha256,'8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7');
assert.deepEqual(rawPins.region,[-1,0]);
let nativeFetch=globalThis.fetch;
const abis=openRawDevelopmentProducer(rawPins,{baseURL:site.href});
assert.equal(abis.parcels.length,2);
await assert.rejects(abis.load('f'.repeat(64)),e=>e.code==='SUCCESSOR_RAW_PARCEL_UNKNOWN');
const results=[];
for(const parcel of abis.parcels)results.push(await abis.load(parcel));
assert(results.every(x=>x.nonAxisAligned&&x.value.a05_admission===null&&x.value.a07_admission===null));
const counts=results.reduce((a,{value:v})=>[a[0]+v.triangles_with_material.length,a[1]+v.raw_development_collision_solids.length],[0,0]);
assert.deepEqual(counts,[514,177]);
assert.deepEqual(results.map(x=>x.value.decision.purpose).sort(),['housing','workshop']);
const tamper=openRawDevelopmentProducer(rawPins,{baseURL:site.href,
 fetchAsset:async(...a)=>{const r=await nativeFetch(...a);return new Response((await r.text())+' ',{headers:r.headers});}});
await assert.rejects(tamper.load(abis.parcels[0]),e=>e.code==='SUCCESSOR_RAW_ABI_INVALID');
const abort=new AbortController();abort.abort('obsolete');
await assert.rejects(abis.load(abis.parcels[0],{signal:abort.signal}),x=>x==='obsolete');
const bogus=await nativeFetch(new URL('successor-input/raw-exteriors/'+'f'.repeat(64)+'.json',site));
assert.equal(bogus.status,404);
await assert.rejects(prepareSuccessorEntry({pageURL:site.href,importSource(){assert.fail('Unadmitted source must never reach renderer');}}),
 e=>e.code==='SUCCESSOR_ROTATED_COLLISION_UNADMITTED'&&/514.*177/.test(e.message));

const elements=new Map(),calls=[];
const el=name=>{
 if(!elements.has(name))elements.set(name,{textContent:'',disabled:true,children:[],
  append(...x){this.children.push(...x);},querySelectorAll(){return [];},
  addEventListener(){},showModal(){this.open=true;},style:{},setAttribute(){}});
 return elements.get(name);
};
globalThis.document={getElementById:el,createElement:n=>el('create-'+n),querySelectorAll:()=>[],addEventListener(){}};
globalThis.window={addEventListener(){}};
globalThis.matchMedia=()=>({matches:false});
globalThis.requestAnimationFrame=()=>1;
globalThis.location=new URL('?qa=1&world=dev-successor',site);
globalThis.fetch=async (url,options)=>{
 const u=new URL(String(url),site);
 assert.equal(u.origin,site.origin);
 assert(u.pathname.startsWith('/successor-input/raw-exteriors/'),'No legacy asset requested');
 calls.push(u.pathname);
 return nativeFetch(u,options);
};
await import(new URL('s1-app.mjs',stage));
for(let i=0;i<800&&!el('error').textContent;i++)await new Promise(r=>setTimeout(r,5));
assert.equal(el('play').disabled,true);
assert.equal(window.STRATA_S1_QA().ready,false);
assert.equal(window.STRATA_S1_QA().feet,null);
assert.match(el('error').textContent,/^SUCCESSOR_ROTATED_COLLISION_UNADMITTED:.*514.*177/);
assert.equal(calls.length,2);
console.log(JSON.stringify({actualRawGeneratorRequests:calls.length,triangles:counts[0],rawSolids:counts[1],
 nativeOrientedTerrainBound:true,legacyFetches:0,playDisabled:true,rendererBooted:false},null,2));
