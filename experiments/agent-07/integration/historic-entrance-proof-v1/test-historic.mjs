import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
const [wasm,terrain,b,o,native]=process.argv.slice(2);
const t=JSON.parse(await readFile(terrain));const rec=k=>Buffer.from(t.chunks.find(c=>c.chunk.join()===k).record_b64,'base64');
const values=[Buffer.from(t.manifest_b64,'base64'),rec('-11,5'),rec('-10,5'),await readFile(b),await readFile(o)];
const {instance:{exports:e}}=await WebAssembly.instantiate(await readFile(wasm));
const u32=i=>{const b=Buffer.alloc(4);b.writeUInt32LE(i);return b;};
const packet=(v=values)=>Buffer.concat([Buffer.from('HEN1'),...v.flatMap(b=>[u32(b.length),b])]);
function probe(p){
 const ptr=e.a07_historic_reserve(p.length);assert(ptr>0);
 new Uint8Array(e.memory.buffer,ptr,p.length).set(p);
 const code=e.a07_historic_verify();
 return [code,JSON.parse(new TextDecoder().decode(new Uint8Array(e.memory.buffer,e.a07_historic_result_ptr(),e.a07_historic_result_len())))];
}
for(const i of [0,1,2,3,4]){
 const q=values.map(b=>Buffer.from(b));q[i][77]^=1;assert.equal(probe(packet(q))[1].status,'REJECTED');
}
assert.equal(probe(Buffer.concat([packet(),Buffer.from([0])]))[1].status,'REJECTED');
const [code,result]=probe(packet());console.log(JSON.stringify(result));
assert.equal(code,0);
if(native){
 const near=(a,b)=>{
  if(typeof a==='number'||typeof b==='number'){assert(typeof a==='number'&&typeof b==='number'&&Math.abs(a-b)<=1e-8);return;}
  if(a!==null&&b!==null&&typeof a==='object'&&typeof b==='object'){
   assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))near(a[k],b[k]);return;
  }
  assert.deepEqual(a,b);
 };
 near(result,JSON.parse(await readFile(native)));
}
assert.equal(result.status,'PASS');
assert.equal(result.open.reached.length,51);
assert.equal(result.open.recoveries,0);
