// Real game entry module + exact legacy data. DOM shim tests dispatch/fail-closed only.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const base=pathToFileURL(resolve(process.argv[2])+'/');
const mode=process.argv[3]??'successor';
const hash=b=>createHash('sha256').update(b).digest('hex');
const staged=JSON.parse(await readFile(new URL('build.json',base),'utf8'));
assert.equal(staged.successorEntry.localOnly,true);assert.equal(staged.successorEntry.publicationAuthorized,false);
for(const [n,h] of Object.entries(staged.assets))assert.equal(hash(await readFile(new URL(n,base))),h,n);
const calls=[];
const elements=new Map();
const el=name=>{
 if(!elements.has(name))elements.set(name,{textContent:'',disabled:true,children:[],
  append(...x){this.children.push(...x);},querySelectorAll(){return [];},
  addEventListener(){},showModal(){this.open=true;},style:{},setAttribute(){}});
 return elements.get(name);
};
globalThis.document={getElementById:el,createElement:n=>el('create-'+n),querySelectorAll:()=>[],addEventListener(){}};
globalThis.window={addEventListener(){}};
globalThis.matchMedia=()=>({matches:false});globalThis.Audio=class {addEventListener(){} pause(){}};
globalThis.requestAnimationFrame=()=>1;
globalThis.location=new URL('http://127.0.0.1:8080/strata/city/?qa=1'+(mode==='successor'?'&world=dev-successor':''));
globalThis.fetch=async input=>{
 const n=String(input);calls.push(n);
 if(n==='./scene.json'||n==='./history.json')return new Response(await readFile(new URL(n,base)));
 return new Response('blocked before data admission in dispatch test',{status:404});
};
await import(new URL('s1-app.mjs',base));
for(let i=0;i<200&&!el('error').textContent;i++)await new Promise(r=>setTimeout(r,5));
assert.equal(el('play').disabled,true);assert.equal(window.STRATA_S1_QA().ready,false);assert.equal(window.STRATA_S1_QA().feet,null);
if(mode==='legacy'){
 assert.deepEqual(calls.slice(0,2),['./scene.json','./history.json']);
 assert(calls.some(n=>n.endsWith('/city-catalog.json')));
 assert(!calls.some(n=>n.includes('successor-input')));
 console.log('PASS default dispatch reaches existing legacy city intake; intercepted asset request stops before renderer');
}else{
 assert.deepEqual(calls,[],'No legacy or generated asset fetched on missing pinned successor');
 assert.match(el('error').textContent,/^SUCCESSOR_PRODUCER_MISSING:/);
 assert.match(el('release-notice').textContent,/Старый город не загружается/);
 const {openS1}=await import(new URL('runtime.mjs',base));
 await assert.rejects(openS1({canvas:null,scene:{stage:'dev-city-successor'}}),e=>e.code==='SUCCESSOR_SOURCE_MISSING');
 const {prepareSuccessorEntry}=await import(new URL('successor-entry.mjs',base));
 await assert.rejects(prepareSuccessorEntry({pageURL:'https://vasysik.github.io/strata/city/?world=dev-successor'}),e=>e.code==='SUCCESSOR_DEV_ONLY');
 const a='a'.repeat(64),b='b'.repeat(64),c='c'.repeat(64),d='d'.repeat(64),e='e'.repeat(64),f='f'.repeat(64);
 const scene={stage:'dev-city-successor',contextId:a,sourceWorld:b,natureContextId:c,planningContextId:d,
  citySha256:e,grammarSha256:f,canonicalWorld:false,E1:false,closedDevelopmentPresence:false,horizon:true,physics:{admissionSha256:a,controllerSha256:b}};
 const json=x=>JSON.stringify(x),reply=x=>new Response(json(x));
 const staticKeys={contextId:a,sourceWorld:b,natureContextId:c,planningContextId:d,citySha256:e,grammarSha256:f,actual:true,payloadSha256:a};
 const arch={schema:'strata-a10-successor-architecture-v1',...staticKeys};
 const terrain={schema:'strata-a10-successor-terrain-v1',...staticKeys};
 const materials={schema:'strata-a10-successor-materials-v1',...staticKeys};
 const pins={schema:'strata-a10-successor-entry-pins-v1',sceneSha256:hash(json(scene)),architectureSha256:hash(json(arch)),
  terrainSha256:hash(json(terrain)),materialsSha256:hash(json(materials)),sourceModuleSha256:hash('pinned code')};
 const inputs={'scene.json':scene,'architecture-receipt.json':arch,'terrain-receipt.json':terrain,'materials-receipt.json':materials};
 let imported=false;
 const run=(pin,fn)=>prepareSuccessorEntry({rootPins:pin,fetchAsset:fn,importSource(){imported=true;throw Error('must never import tampered source');}});
 for(const [name,code] of [['architecture-receipt.json','SUCCESSOR_ARCHITECTURE_MISSING'],
  ['terrain-receipt.json','SUCCESSOR_TERRAIN_MISSING'],['materials-receipt.json','SUCCESSOR_MATERIALS_MISSING']]){
  await assert.rejects(run(pins,u=>{const n=u.pathname.split('/').at(-1);return n===name?new Response(null,{status:404}):reply(inputs[n]);}),x=>x.code===code);
 }
 const old={...scene,contextId:'23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70'};
 await assert.rejects(run({...pins,sceneSha256:hash(json(old))},()=>reply(old)),x=>x.code==='SUCCESSOR_SCENE_INVALID');
 await assert.rejects(run(pins,u=>{const n=u.pathname.split('/').at(-1);return n==='source.mjs'?new Response('tampered source'):reply(inputs[n]);}),x=>x.code==='SUCCESSOR_SOURCE_MISSING');
 assert.equal(imported,false);
 console.log('PASS actual s1-app successor missing inputs; disables Play, no legacy fetch; direct bypass, public host, missing producer/terrain/A06, legacy context and tampered source rejected');
}
