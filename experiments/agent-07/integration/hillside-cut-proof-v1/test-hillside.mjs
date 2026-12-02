import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
const [wasm,terrain,cut,lower,upper,native]=process.argv.slice(2);
if(!upper)throw Error('usage: node test-hillside.mjs WASM dev-terrain.json CUT LOWER UPPER [NATIVE-RECEIPT]');
const t=JSON.parse(await readFile(terrain));
const record=k=>Buffer.from(t.chunks.find(c=>c.chunk.join()===k).record_b64,'base64');
const m=Buffer.from(t.manifest_b64,'base64');
const extras=await Promise.all([cut,lower,upper].map(k=>readFile(k)));
const {instance:{exports:e}}=await WebAssembly.instantiate(await readFile(wasm));
const b32=i=>{const b=Buffer.alloc(4);b.writeUInt32LE(i);return b;};
const fields=[m,...['-10,5','-9,4','-9,5','-8,5'].map(record),...extras];
function pkt(values=fields,seal=1){return Buffer.concat([Buffer.from('HCP1'),b32(seal),...values.flatMap(b=>[b32(b.length),b])]);}
function probe(p){
  const ptr=e.a07_hillside_reserve(p.length);
  assert(ptr>0);
  new Uint8Array(e.memory.buffer,ptr,p.length).set(p);
  const code=e.a07_hillside_verify();
  const bytes=new Uint8Array(e.memory.buffer,e.a07_hillside_result_ptr(),e.a07_hillside_result_len());
  return [code,JSON.parse(new TextDecoder().decode(bytes))];
}
assert.equal(probe(pkt(fields,0))[1].status,'REJECTED');
for(const j of [0,3,5,6,7]){
 const x=fields.map(d=>Buffer.from(d));x[j][Math.floor(x[j].length/2)]^=1;
 assert.equal(probe(pkt(x))[1].status,'REJECTED');
}
const x=[...fields];x[2]=x[1];assert.equal(probe(pkt(x))[1].status,'REJECTED');
assert.equal(probe(Buffer.concat([pkt(),Buffer.from([0])]))[1].status,'REJECTED');
const r=probe(pkt());console.log(JSON.stringify(r[1]));
assert.equal(r[0],0);
if(native){
 const close=(a,b)=>{
  if(typeof a==='number'||typeof b==='number'){assert(typeof a==='number'&&typeof b==='number'&&Math.abs(a-b)<=1e-8);return;}
  if(a!==null&&b!==null&&typeof a==='object'&&typeof b==='object'){
   assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))close(a[k],b[k]);return;
  }
  assert.deepEqual(a,b);
 };
 close(r[1],JSON.parse(await readFile(native)));
}
assert.equal(r[1].status,'PASS');
assert.equal(r[1].edited.recoveries,0);
