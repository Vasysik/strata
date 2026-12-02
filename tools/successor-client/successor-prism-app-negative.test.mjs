// Genuine shared s1-app dispatch with live endpoint and both actual WASM modules.
// A missing graphics device must stop before Play rather than fake GPU proof.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {relative} from 'node:path';
const cwd=resolve(process.argv[2]),stage=pathToFileURL(cwd+'/'),http=new URL(process.argv[3]);
const nativeFetch=globalThis.fetch,requests=[];
globalThis.location=new URL('?world=dev-successor&qa=1',http);
globalThis.window={addEventListener(){}};
globalThis.matchMedia=()=>({matches:false});
globalThis.requestAnimationFrame=()=>1;globalThis.cancelAnimationFrame=()=>{};
let gpuRequests=0;
globalThis.HTMLCanvasElement=class {getContext(type){assert.equal(type,'webgl2');gpuRequests++;return null;}};
const elements=new Map(),canvas=new HTMLCanvasElement();
const el=name=>{
 if(name==='view')return canvas;
 if(!elements.has(name))elements.set(name,{textContent:'',disabled:true,children:[],
  append(...x){this.children.push(...x);},querySelectorAll(){return [];},
  addEventListener(){},showModal(){this.open=true;},style:{},setAttribute(){}});
 return elements.get(name);
};
globalThis.document={getElementById:el,createElement:n=>el('create-'+n),querySelectorAll:()=>[],addEventListener(){}};
globalThis.fetch=async (input,opts)=>{
 const u=new URL(String(input),http);
 if(u.protocol==='blob:')return nativeFetch(u,opts);
 const target=u.protocol==='file:'?new URL(relative(cwd,fileURLToPath(u)),http):u;
 assert.equal(target.origin,http.origin);
 assert(target.pathname.startsWith('/successor-input/')||target.pathname==='/render/strata_a02.wasm','No legacy scene, history or rendering data expected: '+target.pathname);
 requests.push(target.pathname);
 return nativeFetch(target,opts);
};
await import(new URL('s1-app.mjs',stage));
for(let i=0;i<1200&&!el('error').textContent;i++)await new Promise(r=>setTimeout(r,5));
assert.equal(gpuRequests,1,'Real A02 WebGL2 backend should be reached with exact inputs');
assert.equal(el('error').textContent,'WebGL2 unavailable');
assert.equal(el('play').disabled,true);
assert.equal(window.STRATA_S1_QA().ready,false);
assert.equal(window.STRATA_S1_QA().feet,null);
assert.equal(requests.filter(x=>x.startsWith('/successor-input/raw-exteriors/')).length,2);
assert(requests.includes('/successor-input/a07-successor-prism.wasm')&&requests.includes('/successor-input/dev-terrain.json'));
console.log(JSON.stringify({sharedAppReachedRealWebGL2Gate:true,actualA07AndA02WasmLoaded:true,
 noGpuDeviceFailClosed:true,legacyRequests:0,playDisabled:true},null,2));
