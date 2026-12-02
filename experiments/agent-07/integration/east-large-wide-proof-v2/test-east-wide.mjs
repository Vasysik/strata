import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
const [wasm,terrain,base,raw,native]=process.argv.slice(2);
if(!native)throw Error('usage: node test-east-wide.mjs WASM TERRAIN RESERVE WHOLE NATIVE');
const t=JSON.parse(await readFile(terrain));const rec=t.chunks.find(t=>t.chunk.join()==='5,3');
const bytes=[Buffer.from(t.manifest_b64,'base64'),Buffer.from(rec.record_b64,'base64'),await readFile(base),await readFile(raw)];
const {instance:{exports:e}}=await WebAssembly.instantiate(await readFile(wasm));
const f=k=>e['a07_east_wide_'+k];
const u=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const pkt=(a=bytes)=>Buffer.concat([Buffer.from('ELS2'),...a.flatMap(b=>[u(b.length),b])]);
function probe(p){
 const ptr=f('reserve')(p.length);assert(ptr>0);new Uint8Array(e.memory.buffer,ptr,p.length).set(p);
 const code=f('verify')();const txt=new TextDecoder().decode(new Uint8Array(e.memory.buffer,f('result_ptr')(),f('result_len')()));
 return [code,JSON.parse(txt)];
}
for(let i=0;i<4;i++){
 const a=bytes.map(x=>Buffer.from(x));a[i][60]^=1;assert.equal(probe(pkt(a))[1].status,'REJECTED');
}
assert.equal(probe(Buffer.concat([pkt(),Buffer.from([0])]))[1].status,'REJECTED');
const [code,v]=probe(pkt());console.log(JSON.stringify(v));assert.equal(code,0);
function same(a,b){
 if(typeof a==='number'||typeof b==='number'){assert(typeof a==='number'&&typeof b==='number'&&Math.abs(a-b)<1e-8);return;}
 if(a!==null&&b!==null&&typeof a==='object'&&typeof b==='object'){
   assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))same(a[k],b[k]);return;
 }
 assert.deepEqual(a,b);
}
same(v,JSON.parse(await readFile(native)));
assert.equal(v.status,'PASS');
assert.equal(v.actual_sections.length,2);

assert.deepEqual(v.actual_sections[1].ordinary_offset_controls.map(r=>[r.target_offset_cm,r.physical_pass]),[[-25,true],[25,true]]);
