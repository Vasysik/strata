// Real independent native/WASM heavy route probe; no browser claim.
import { readFile } from 'node:fs/promises';
import { strict as assert } from 'node:assert';
const [wasmPath,terrainPath,heavyPath,nativeReceipt] = process.argv.slice(2);
if(!heavyPath) throw Error('usage: node test-heavy.mjs WASM DEV-TERRAIN.json RAW-HEAVY.json [NATIVE-RECEIPT.json]');
const raw=await readFile(heavyPath);
const terrain=JSON.parse(await readFile(terrainPath,'utf8'));
const record=terrain.chunks.find(x=>x.chunk[0]===-10&&x.chunk[1]===4);
const manifest=Buffer.from(terrain.manifest_b64,'base64');
const tile=Buffer.from(record.record_b64,'base64');
const {instance:{exports:e}}=await WebAssembly.instantiate(await readFile(wasmPath));
const u32=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const blob=b=>[u32(b.length),b];
const packet=(m,t,r)=>Buffer.concat([Buffer.from('AHP1'),...blob(m),...blob(t),...blob(r)]);
function probe(p) {
 const ptr=e.a07_heavy_reserve(p.length); assert(ptr>0);
 new Uint8Array(e.memory.buffer,ptr,p.length).set(p);
 const code=e.a07_heavy_verify();
 const bytes=new Uint8Array(e.memory.buffer,e.a07_heavy_result_ptr(),e.a07_heavy_result_len());
 return [code,JSON.parse(new TextDecoder().decode(bytes))];
}
const badCivic=Buffer.from(raw);badCivic[75]^=1;
assert.equal(probe(packet(manifest,tile,badCivic))[1].status,'REJECTED');
const badTile=Buffer.from(tile);badTile[150]^=1;
assert.equal(probe(packet(manifest,badTile,raw))[1].status,'REJECTED');
const [code,result]=probe(packet(manifest,tile,raw));
console.log(JSON.stringify(result,null,2));
assert.equal(code,0,'exact packet rejected');
if(nativeReceipt) {
 const native=JSON.parse(await readFile(nativeReceipt,'utf8'));
 for(const k of ['status','reason','first_blocked_index','role','ticks','tick','material'])
  assert.deepEqual(result[k],native[k],'native/WASM control field '+k);
 assert.deepEqual(result.reached.map(x=>[x.role,x.tick,x.material]),native.reached.map(x=>[x.role,x.tick,x.material]));
 const near=(a,b)=>{if(!a&&!b)return;assert(a&&b);for(let i=0;i<3;i++)assert(Math.abs(a[i]-b[i])<=1e-8,'native/WASM positional divergence');};
 for(const k of ['begin_m','end_m','feet_m','target_m'])near(result[k],native[k]);
 result.reached.forEach((v,i)=>near(v.feet_m,native.reached[i].feet_m));
}
assert.equal(result.status,'PASS','existing physical route failed at '+result.first_blocked_index+' '+result.role);
assert.equal(result.reached.length,158);
assert.equal(result.recoveries,0);
