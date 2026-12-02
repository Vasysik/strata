// Real AGS1 local DEV stage smoke. Run on exact independently pinned inputs.
import { readFile } from 'node:fs/promises';
import { strict as assert } from 'node:assert';
const [wasmPath,terrainPath,housingPath,workshopPath] = process.argv.slice(2);
if (!workshopPath) throw Error('usage: node test-pilot.mjs WASM DEV-TERRAIN.json RAW-HOUSING.json RAW-WORKSHOP.json');
const terrain = JSON.parse(await readFile(terrainPath,'utf8'));
const manifest = Buffer.from(terrain.manifest_b64,'base64');
const tiles = terrain.chunks.map(t=>Buffer.from(t.record_b64,'base64'));
const buildings = await Promise.all([housingPath,workshopPath].map(x=>readFile(x)));
const {instance:{exports:e}} = await WebAssembly.instantiate(await readFile(wasmPath));
const i32 = n => {const o=Buffer.alloc(4);o.writeUInt32LE(n);return o;};
const i64 = n => {const o=Buffer.alloc(8);o.writeBigInt64LE(BigInt(n));return o;};
const blob = b => [i32(b.length),b];
const packet = (rev, ts=tiles, ps=buildings, m=manifest) => Buffer.concat([
  Buffer.from('AGS1'), Buffer.from('93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0','hex'),
  i32(rev), ...[-101250,76800,48750].map(i64), ...blob(m),i32(ts.length),...ts.flatMap(blob),
  i32(ps.length),...ps.flatMap(blob),
]);
function prepare(p) {
  const ptr=e.a07_successor_reserve(p.length);
  assert(ptr>0);new Uint8Array(e.memory.buffer,ptr,p.length).set(p);
  return e.a07_successor_prepare();
}
const pose = () => [0,1,2,3,4,5,6,7,8].map(e.a07_successor_read);
const invalid=packet(1);invalid[4]^=1;
assert.notEqual(prepare(invalid),0,'wrong planning context accepted');
const badTile=Buffer.from(tiles[0]);badTile[150]^=1;
assert.notEqual(prepare(packet(1,[badTile,...tiles.slice(1)])),0,'tampered tile accepted');
assert.notEqual(prepare(packet(1,tiles.slice(1))),0,'missing tile accepted');
assert.notEqual(prepare(packet(1,[tiles[1],...tiles.slice(1)])),0,'duplicated tile accepted');
assert.notEqual(prepare(packet(1,tiles,[buildings[0],buildings[0]])),0,'duplicate building accepted');
const badBuilding=Buffer.from(buildings[0]);badBuilding[75]^=1;
assert.notEqual(prepare(packet(1,tiles,[badBuilding,buildings[1]])),0,'tampered building accepted');
assert.equal(prepare(packet(1)),0,'exact packet rejected');
assert.equal(e.a07_successor_read(8),0,'prepared state leaked');
assert.equal(e.a07_successor_validate(1),0);
assert.equal(e.a07_successor_commit(1),0);
assert.equal(e.a07_successor_read(8),0,'unsealed initial stage leaked');
assert.notEqual(e.a07_successor_advance(16666667n,1,0,0),0,'unsealed physics stepped');
assert.equal(e.a07_successor_seal(1),0);
const start=pose();
assert.equal(start[8],1);
assert.equal(start[3],1);
assert.equal(start[6],0);
assert(Math.hypot(start[0]+1012.5,start[2]-487.5)<.51,'unexpected horizontal spawn movement');
const bearing=[40,10], len=Math.hypot(...bearing);
for(let f=0;f<240;f++){
  assert.equal(e.a07_successor_advance(16666667n,bearing[0]/len,bearing[1]/len,0),0);
}
const end=pose(), distance=Math.hypot(end[0]-start[0],end[2]-start[2]);
assert(distance>2,'verified held input failed to advance ground pose');
assert(end[5]>0 && end[6]===0 && end[7]===0,'not a clean physical walk');
assert.notEqual(prepare(packet(1)),0,'stale revision accepted');
assert.equal(prepare(packet(2,[...tiles].reverse(),[...buildings].reverse())),0);
assert.equal(e.a07_successor_validate(2),0);
assert.equal(e.a07_successor_commit(2),0);
assert.deepEqual(pose(),end,'unsealed replacement exposed different pose');
assert.equal(e.a07_successor_rollback(2),0);
assert.deepEqual(pose(),end,'rollback did not restore exact controller pose');
assert.equal(prepare(packet(3)),0);
assert.equal(e.a07_successor_commit(3),0);
assert.equal(e.a07_successor_seal(3),0);
const replacement=pose();
assert.deepEqual(replacement.slice(0,4),end.slice(0,4));
assert.equal(replacement[4],3);
assert.deepEqual(replacement.slice(5),end.slice(5));
console.log(JSON.stringify({status:'PASS',start,end,distance,malformedRejected:true,rollback:true,scene:'bounded source-pinned local A07 only'},null,2));
