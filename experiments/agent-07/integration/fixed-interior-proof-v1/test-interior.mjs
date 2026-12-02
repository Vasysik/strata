// Real independent native/WASM fixed interior route probe; no browser claim.
import { readFile } from 'node:fs/promises';
import { strict as assert } from 'node:assert';
const [wasmPath,terrainPath,heavyPath,overlayPath,nativeReceipt] = process.argv.slice(2);
if(!overlayPath) throw Error('usage: node test-interior.mjs WASM DEV-TERRAIN.json RAW-HEAVY.json RAW-OVERLAY.json [NATIVE-RECEIPT.json]');
const overlay=await readFile(overlayPath);
const raw=await readFile(heavyPath);
const terrain=JSON.parse(await readFile(terrainPath,'utf8'));
const record=terrain.chunks.find(x=>x.chunk[0]===-10&&x.chunk[1]===4);
const manifest=Buffer.from(terrain.manifest_b64,'base64');
const tile=Buffer.from(record.record_b64,'base64');
const {instance:{exports:e}}=await WebAssembly.instantiate(await readFile(wasmPath));
const u32=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const blob=b=>[u32(b.length),b];
const packet=(m,t,r,o)=>Buffer.concat([Buffer.from('AIP1'),...blob(m),...blob(t),...blob(r),...blob(o)]);
function probe(p) {
 const ptr=e.a07_fixed_interior_reserve(p.length); assert(ptr>0);
 new Uint8Array(e.memory.buffer,ptr,p.length).set(p);
 const code=e.a07_fixed_interior_verify();
 const bytes=new Uint8Array(e.memory.buffer,e.a07_fixed_interior_result_ptr(),e.a07_fixed_interior_result_len());
 return [code,JSON.parse(new TextDecoder().decode(bytes))];
}
const flip=(b,i)=>{const n=Buffer.from(b);n[i]^=1;return n;};
assert.equal(probe(packet(manifest,flip(tile,150),raw,overlay))[1].status,'REJECTED');
assert.equal(probe(packet(manifest,tile,flip(raw,75),overlay))[1].status,'REJECTED');
assert.equal(probe(packet(manifest,tile,raw,flip(overlay,75)))[1].status,'REJECTED');
assert.equal(probe(Buffer.concat([packet(manifest,tile,raw,overlay),Buffer.from([0])]))[1].status,'REJECTED');
const [code,result]=probe(packet(manifest,tile,raw,overlay));
console.log(JSON.stringify(result));
assert.equal(code,0,'exact packet rejected');
const near=(a,b)=>{
 if(typeof a==='number'||typeof b==='number') {assert(typeof a==='number'&&typeof b==='number'&&Math.abs(a-b)<=1e-8,'native/WASM numeric divergence '+a+' '+b);return;}
 if(a!==null&&b!==null&&typeof a==='object'&&typeof b==='object') {assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a)) near(a[k],b[k]);return;}
 assert.deepEqual(a,b);
};
if(nativeReceipt) near(result,JSON.parse(await readFile(nativeReceipt,'utf8')));
assert.equal(result.status,'PASS','fixed-state route failed');
assert.equal(result.stair_control.reached.length,158);
assert.equal(result.stair_control.recoveries,0);
assert.equal(result.all_open.recoveries,0);
assert.equal(result.closed_leaf_contact,true);
