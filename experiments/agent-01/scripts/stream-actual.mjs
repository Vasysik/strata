// Actual official 004 records, not generated test substitutes.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { openWorldRuntime, createChunkStream, fetchTile } from '../../../crates/strata-web/www/world-stream.mjs';

const [wasmFile, actual] = process.argv.slice(2);
assert(wasmFile && actual);
const read = p => new Uint8Array(readFileSync(join(actual, p)));
const sha = b => createHash('sha256').update(b).digest('hex');
const worldId = '347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b';
const manifest = read('genesis/manifest.bin'), generator = read('genesis/generator.txt'), parameters = read('genesis/params.txt');
assert.equal(sha(manifest), '78d623e423a654c8272bac3db6e1d980c5a1c2331815655185954d516a10f08d');
assert.equal(sha(generator), 'a48505e2161be29101f9d1ef78fe036e8a52d358438c2823cb55dded5232af60');
assert.equal(sha(parameters), 'e02c56581a67a0f9c429ceb3326ab576c57cf5490c9be15e644a8d8afb5425a5');
const wasm = new Uint8Array(readFileSync(wasmFile));
const options = {worldId, manifest, generator, parameters};
const runtime = await openWorldRuntime(wasm, options);
const tampered = generator.slice(); tampered[0] ^= 1;
await assert.rejects(openWorldRuntime(wasm, {...options, generator: tampered}), /rejected/);
await assert.rejects(openWorldRuntime(wasm, {...options, worldId: '00'.repeat(32)}), /rejected/);
const catalog = new Map();
for (const [side, binHash, csvHash] of [
  ['west','df5d205d07d399e9e7196b6d0342056ac49dc7388a5e6d7dff17bfcc236a4b5a','d3d7e88329be09247262f9319816af706a2b9ec31375a81223f558879980b0fc'],
  ['east','461bee11a69849169944c7612fdb5ac3e3f0b694ec87f00a7b2b1a754d56941e','bc333bb18c45169f264cf4186cf2e825f7b18cb2dc93836a179d0bad4dc58215']
]) {
  const bin = read('natural/'+side+'-0.bin'), csv = read('natural/'+side+'-0.csv');
  assert.equal(sha(bin), binHash); assert.equal(sha(csv), csvHash);
  assert.equal(bin.length, 1600*1057);
  const rows = new TextDecoder().decode(csv).trimEnd().split('\n');
  assert.equal(rows.shift(), 'cx,cz,hash'); assert.equal(rows.length, 1600);
  rows.forEach((row,i) => {
    const [x,z,hash] = row.split(',');
    const bytes = bin.slice(i*1057,(i+1)*1057);
    const request = {cx:BigInt(x),cz:BigInt(z),epoch:0,layer:0};
    runtime.verifyTile(request,hash,bytes);
    assert(!catalog.has(x+'/'+z)); catalog.set(x+'/'+z,{bytes,hash});
  });
}
assert.equal(catalog.size,3200);
const first = runtime.window(-1n,175000n,2);
assert.equal(first.length,25); assert.equal(first[0].cx,-1n); assert.equal(first[0].cz,17n);
for(const q of first) {
  const b = Buffer.alloc(48); Buffer.from(worldId,'hex').copy(b);
  b.writeBigInt64LE(q.cx,32); b.writeBigInt64LE(q.cz,40);
  assert.equal(q.chunkId,createHash('sha256').update('STRATA/chunk/C1\0').update(b).digest('hex'));
}
assert.deepEqual(first,runtime.window(-10000n,170000n,2));
assert.throws(()=>runtime.window(-1,175000n,2),/BigInt/);
assert.throws(()=>runtime.window(0n,0n,9));
const sample = catalog.get('-1/17'), request = {...first[0],epoch:0,layer:0};
const damaged = sample.bytes.slice(); damaged[87] ^= 1;
assert.throws(()=>runtime.verifyTile(request,sample.hash,damaged));
assert.throws(()=>runtime.verifyTile({...request,epoch:1},sample.hash,sample.bytes));
assert.throws(()=>runtime.verifyTile({...request,cx:0n},sample.hash,sample.bytes));
const parcel=read('history/selected-parcel.bin');
assert.equal(sha(parcel),'2083e5c9b46bafb3542ac65ca33838023b2dc5f427c485c677999c51f26f7acc');
const parcelChunks=runtime.parcelChunks('c706c447c578f39fb1c5e0cc147833af656c803a388bcd3c4fc5a37b2b6223cb',parcel);
assert(parcelChunks.length>=1 && parcelChunks.length<=4);
assert.throws(()=>runtime.parcelChunks('00'.repeat(32),parcel));
// Deterministic delayed provider intentionally ignores abort until released.
let peak=0, active=0, calls=0, cancelled=0, pending=[];
const key=r=>r.cx+'/'+r.cz;
const stream=createChunkStream(runtime,{
  expectedHash:r=>catalog.get(key(r))?.hash,
  getTile:(r,{signal})=>new Promise(resolve=>{
    active++;calls++;peak=Math.max(peak,active);
    signal.addEventListener('abort',()=>{cancelled++},{once:true});
    pending.push(()=>{active--;resolve(catalog.get(key(r)).bytes)});
  }),
  maxInflight:4
});
const flush=()=>new Promise(resolve=>setImmediate(resolve));
stream.update(-200000n,175000n,2,0,0);await flush();
assert.equal(pending.length,4);
stream.update(200000n,175000n,2,0,0);assert.equal(cancelled,4);assert.equal(stream.snapshot().inflight,4);
while(!stream.snapshot().ready){
  assert(pending.length>0);
  const batch=pending;pending=[];batch.forEach(f=>f());await flush();
}
assert.equal(peak,4);assert.equal(stream.snapshot().resident,25);
assert.equal(stream.snapshot().residentBytes,25*1057);
assert(stream.tiles().every(t=>t.request.cx>=18n && t.request.cx<=22n));
const oldCalls=calls;stream.update(200001n,175001n,2,0,0);await stream.settle();assert.equal(calls,oldCalls);
const copy=stream.tiles()[0];copy.bytes[0]^=1;assert.notEqual(copy.bytes[0],stream.tiles()[0].bytes[0]);
stream.dispose();assert.equal(stream.snapshot().resident,0);
const bad=createChunkStream(runtime,{expectedHash:r=>catalog.get(key(r))?.hash,getTile:async()=>damaged});
bad.update(-1n,175000n,0,0,0);assert.equal((await bad.settle()).failures,1);assert.equal(bad.snapshot().resident,0);bad.dispose();
runtime.close();assert.throws(()=>runtime.window(0n,0n,0),/closed/);
// Bounded HTTP reader negative and positive controls on actual bytes.
const dataUrl=b=>'data:application/octet-stream;base64,'+Buffer.from(b).toString('base64');
assert.deepEqual(await fetchTile(dataUrl(sample.bytes)),sample.bytes);
await assert.rejects(fetchTile(dataUrl(sample.bytes.slice(1))),/Truncated/);
await assert.rejects(fetchTile(dataUrl(new Uint8Array(1058))),/Oversized/);
console.log(JSON.stringify({worldId,verifiedActualTiles:catalog.size,parcelChunks:parcelChunks.map(q=>[String(q.cx),String(q.cz)]),peakInflight:peak,cancelled,calls,residentBytes:25*1057,staleAdmission:0}));
