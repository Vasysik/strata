// Isolated Node WASM benchmark. No fetch, renderer, rAF, browser or publication.
import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
const [verifier, ...argv]=process.argv.slice(2);
if(argv.length<10)throw Error('usage: node profile-unified.mjs test-unified.mjs WASM CARRIER INDEX PARCELS HEAVY HEN CUT LOWER UPPER ROUTE');
let script=await readFile(verifier,'utf8');
function change(before,after){
 const parts=script.split(before);assert.equal(parts.length,2,'exact authored replay marker drift');
 script=parts.join(after);
}
change("const f=k=>e['a07_unified_'+k];", `const perf=[];
let span=null;
const events=new Set(['reserve','prepare','validate','commit','seal','rollback']);
const f=k=>{
 const fn=e['a07_unified_'+k];
 if(!span||!events.has(k))return fn;
 return (...a)=>{
  const t=performance.now();const result=fn(...a);
  span.calls.push({op:k,ms:performance.now()-t,return:result});
  return result;
 };
};`);
change("new Uint8Array(e.memory.buffer,p,b.length).set(b);return f('prepare')();",
       "const t=performance.now();new Uint8Array(e.memory.buffer,p,b.length).set(b);if(span)span.calls.push({op:'copy',ms:performance.now()-t});return f('prepare')();");
change(" const a=stable();\n const h=a[14],hv=a[12];"," const a=stable();\n span={from:a[9],to:w,rev,rollbackIncluded:roll,calls:[]};\n const h=a[14],hv=a[12];");
change(" swaps.push({old:a,next:b,rollback:roll});"," swaps.push({old:a,next:b,rollback:roll});\n perf.push(span);span=null;");
change("scope:'one actual controller across bound west historic, original road and hillside physics; no paving render/browser performance'",
       "perf,scope:'same actual authored route, resident bytes with direct synchronous Node WASM timings; no source loading, GPU, or browser FPS measured'");
process.argv=[process.argv[0],verifier,...argv];
await import('data:text/javascript;base64,'+Buffer.from(script).toString('base64'));
