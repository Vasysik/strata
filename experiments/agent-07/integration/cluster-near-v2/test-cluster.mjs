// Real AGC2 two-window streaming proof. All source records originate outside the checker.
import { readFile } from 'node:fs/promises';
import { strict as assert } from 'node:assert';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
const [wasmPath,terrainPath,indexPath,parcelDir] = process.argv.slice(2);
if (!parcelDir) throw Error('usage: node test-cluster.mjs WASM DEV-TERRAIN.json CLUSTER-INDEX.json PARCELS-DIR');
const indexBytes=await readFile(indexPath);
assert.equal(createHash('sha256').update(indexBytes).digest('hex'),'954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da');
const index = JSON.parse(indexBytes);
const terrain = JSON.parse(await readFile(terrainPath,'utf8'));
const manifest = Buffer.from(terrain.manifest_b64,'base64');
const {instance:{exports:e}} = await WebAssembly.instantiate(await readFile(wasmPath));
const i32 = n => {const o=Buffer.alloc(4);o.writeUInt32LE(n);return o;};
const i64 = n => {const o=Buffer.alloc(8);o.writeBigInt64LE(BigInt(n));return o;};
const b32 = s => Buffer.from(s,'hex');
const blob = b => [i32(b.length),b];
const span=new Map([[-11,[-1100,-970]],[-10,[-1000,-880]],[-9,[-900,-700]]]);
const windows={};
for(const [west,[x0,x1]] of span){
  const closed=terrain.chunks.filter(t=>t.chunk[0]>=west&&t.chunk[0]<west+2).map(t=>Buffer.from(t.record_b64,'base64'));
  const needed=index.parcels.filter(({bounds_xz_numerator_cm:[a,b,c,d]})=>
    a<=x1*1e8&&c>=x0*1e8&&b<=600*1e8&&d>=400*1e8);
  const bytes=await Promise.all(needed.map(x=>readFile(join(parcelDir,x.parcel_id+'.json'))));
  assert.equal(closed.length,4);
  assert(needed.length<37);
  windows[west]={closed,bytes,nominal:needed.reduce((n,x)=>n+x.solid_count,0)};
}
const packet = (rev, west, ts=windows[west].closed, ps=windows[west].bytes) => Buffer.concat([
  Buffer.from('AGC2'),b32(index.planning_context),b32(index.cluster_content_sha256),
  b32('954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da'),
  i32(rev),i64(west),...blob(manifest),i32(ts.length),...ts.flatMap(blob),i32(ps.length),...ps.flatMap(blob),
]);
function prepare(p) {
  const ptr=e.a07_cluster_reserve(p.length);
  assert(ptr>0);new Uint8Array(e.memory.buffer,ptr,p.length).set(p);
  return e.a07_cluster_prepare();
}
const pose = () => Array.from({length:11},(_,i)=>e.a07_cluster_read(i));
const west=windows[-11];
const invalid=packet(1,-11);invalid[36]^=1;
assert.notEqual(prepare(invalid),0,'wrong cluster commitment accepted');
assert.notEqual(prepare(packet(1,-11,west.closed,west.bytes.slice(1))),0,'missing source parcel accepted');
assert.notEqual(prepare(packet(1,-11,west.closed,[west.bytes[1],...west.bytes.slice(1)])),0,'duplicate source accepted');
const bad=Buffer.from(west.bytes[0]);bad[75]^=1;
assert.notEqual(prepare(packet(1,-11,west.closed,[bad,...west.bytes.slice(1)])),0,'tampered source accepted');
assert.notEqual(prepare(packet(1,-11,[windows[-9].closed[0],...west.closed.slice(1)])),0,'wrong tile subset accepted');
assert.notEqual(prepare(packet(1,-9)),0,'spawn into distant window accepted');
assert.equal(prepare(packet(1,-11)),0,'exact west window rejected');
assert.equal(e.a07_cluster_validate(1),0);
assert.equal(e.a07_cluster_commit(1),0);
assert.equal(e.a07_cluster_read(8),0,'unsealed initial stage leaked');
assert.equal(e.a07_cluster_seal(1),0);
const first=pose();
assert.equal(first[8],1);
assert.equal(first[9],-11);
assert.equal(first[10],3103,'west effective prism count differs from independent source window');
const bearing=[40,10], len=Math.hypot(...bearing);
const walk=n=>{
  for(let f=0;f<n;f++)
    assert.equal(e.a07_cluster_advance(16666667n,bearing[0]/len,bearing[1]/len,0),0);
};
walk(280);
const inOverlap=pose();
assert(inOverlap[0]>-999.65&&inOverlap[0]<-970.35,'actual walk failed to enter certified overlap');
assert.equal(inOverlap[6],0);
assert.notEqual(prepare(packet(2,-9)),0,'non-overlapping replacement accepted');
const middle=windows[-10];
assert.equal(prepare(packet(2,-10,[...middle.closed].reverse(),[...middle.bytes].reverse())),0);
assert.equal(e.a07_cluster_validate(2),0);
assert.equal(e.a07_cluster_commit(2),0);
assert.deepEqual(pose(),inOverlap);
assert.equal(e.a07_cluster_rollback(2),0);
assert.deepEqual(pose(),inOverlap);
assert.notEqual(prepare(packet(2,-10)),0,'rolled-back revision accepted');
assert.equal(prepare(packet(3,-10)),0);
assert.equal(e.a07_cluster_commit(3),0);
assert.equal(e.a07_cluster_seal(3),0);
const replaced=pose();
assert.deepEqual(replaced.slice(0,4),inOverlap.slice(0,4));
assert.deepEqual(replaced.slice(5,8),inOverlap.slice(5,8));
assert.equal(replaced[9],-10);
assert.equal(replaced[10],3020,'middle effective prism count differs from independent source window');
walk(180);
const after=pose();
assert(Math.hypot(replaced[0]-after[0],replaced[2]-after[2])>2,'new window cannot continue physical motion');
assert.equal(after[6],0);
assert.equal(after[7],0);
console.log(JSON.stringify({status:'PASS',first,inOverlap,replaced,after,bounded:true,rejected:6,exactPose:true,rollback:true},null,2));
