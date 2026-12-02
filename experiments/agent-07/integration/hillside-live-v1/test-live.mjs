import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
const [wasm,carrier,cut,lower,upper,native]=process.argv.slice(2);
if(!native)throw Error('usage: node test-live.mjs WASM dev-terrain.json CUT LOWER UPPER NATIVE-HCP1-RECEIPT');
const data=JSON.parse(await readFile(carrier));
const hashes=[
 '67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c',
 'c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9',
 '0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b',
 'fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305'
];
const sha=b=>createHash('sha256').update(b).digest('hex');
const fresh=await Promise.all([carrier,cut,lower,upper].map(x=>readFile(x)));
fresh.forEach((b,i)=>assert.equal(sha(b),hashes[i]));
const record=k=>Buffer.from(data.chunks.find(c=>c.chunk.join()===k).record_b64,'base64');
const inputs=[Buffer.from(data.manifest_b64,'base64'),
  ...['-10,5','-9,4','-9,5','-8,5'].map(record),...fresh.slice(1)];
const b32=i=>{const b=Buffer.alloc(4);b.writeUInt32LE(i);return b;};
const pkt=(rev,blobs=inputs)=>Buffer.concat([Buffer.from('HCL1'),b32(rev),...blobs.flatMap(b=>[b32(b.length),b])]);
const wb=await readFile(wasm);
const {instance:{exports:e}}=await WebAssembly.instantiate(wb);
const f=k=>e['a07_hillside_live_'+k];
const pose=()=>Array.from({length:18},(_,i)=>f('read')(i));
const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
function prepare(b){
 const ptr=f('reserve')(b.length);assert(ptr>0);
 new Uint8Array(e.memory.buffer,ptr,b.length).set(b);
 return f('prepare')();
}

const reject=b=>assert.notEqual(prepare(b),0);
reject(pkt(0));
for(const i of [0,3,5,6,7]){
 const v=inputs.map(b=>Buffer.from(b));v[i][30]^=1;reject(pkt(1,v));
}
const perm=[...inputs];[perm[1],perm[2]]=[perm[2],perm[1]];reject(pkt(1,perm));
reject(pkt(1,inputs.slice(0,-1)));
reject(Buffer.concat([pkt(1),Buffer.from([0])]));
assert.equal(pose()[8],0);assert.equal(pose()[12],0);
assert.notEqual(step(.58,0),0);
assert.equal(prepare(pkt(1)),0);
assert.equal(f('validate')(1),0);
assert.equal(f('commit')(1),0);
assert.equal(pose()[8],0);assert.notEqual(step(.58,0),0);
assert.equal(f('rollback')(1),0);
assert.equal(pose()[8],0);
reject(pkt(1));
assert.equal(prepare(pkt(2)),0);
assert.equal(f('abort')(2),0);
reject(pkt(2));
assert.equal(prepare(pkt(3)),0);
assert.equal(f('commit')(3),0);
assert.notEqual(f('seal')(99),0);
assert.equal(pose()[8],0);
assert.equal(f('seal')(3),0);
const start=pose();
assert.deepEqual(start.slice(8),[1,-9,94,5,1,230,28,14,0,1]);
assert.equal(start[5],0);
const exact=JSON.parse(await readFile(native,'utf8'));
assert.equal(exact.status,'PASS');assert.equal(exact.uncut_control.i,66);
const witness=exact.edited.visited;
assert.equal(witness.length,103);
assert.deepEqual(witness[0].expected,[-875,768.275,512.5]);
assert.equal(exact.edited.recoveries,0);
const epsilon=(a,b)=>assert(Math.abs(a-b)<=1e-8,JSON.stringify({a,b}));
let meters=0,minY=start[1],sealedWhileBelow=false,rolledBackWhileBelow=false;
for(const w of witness){
 let done=false;
 for(let it=0;it<1500;it++){
  const old=pose();
  const dx=w.expected[0]-old[0], dz=w.expected[2]-old[2], xz=Math.hypot(dx,dz);
  if(xz<=.052&&old[3]===1){
   w.feet.forEach((n,i)=>epsilon(n,old[i]));
   assert.equal(w.material,old[17]);assert.equal(w.tick,old[5]);
   if(w.role==='basement-room'&&!rolledBackWhileBelow){
    assert(old[1]<766);
    assert.equal(prepare(pkt(4)),0);
    assert.equal(f('validate')(4),0);
    assert.equal(f('commit')(4),0);
    assert.deepEqual(pose(),old);
    assert.notEqual(step(.58,0),0);
    assert.equal(f('rollback')(4),0);
    assert.deepEqual(pose(),old);
    reject(pkt(4));
    rolledBackWhileBelow=true;

    assert.equal(prepare(pkt(5)),0);
    assert.equal(f('commit')(5),0);
    assert.deepEqual(pose(),old);
    assert.equal(f('seal')(5),0);
    const now=pose();assert.equal(now[4],5);now[4]=old[4];
    assert.deepEqual(now,old);
    sealedWhileBelow=true;
   }
   done=true;break;
  }
  const [x,z]=xz<=.052?[0,0]:[.58*dx/xz,.58*dz/xz];
  assert.equal(step(x,z),0);
  const q=pose();const h=Math.hypot(q[0]-old[0],q[2]-old[2]);
  assert(q[5]===old[5]+1&&q[6]===0&&q[7]===0&&h<=.065&&Math.abs(q[1]-old[1])<=.321);
  meters+=h;minY=Math.min(minY,q[1]);
 }
 assert(done,'HCL1 failed source waypoint '+JSON.stringify(w));
}
const end=pose();
assert.equal(end[5],4953);assert.equal(end[6],0);
epsilon(exact.edited.distance_m,meters);epsilon(exact.edited.minimum_y_m,minY);
assert(rolledBackWhileBelow&&sealedWhileBelow);
console.log(JSON.stringify({status:'PASS',wasmSha256:sha(wb),start,end,meters,minY,
 ticks:end[5],acceptedSourceWitnesses:witness.length,rollbackWhileBelow:rolledBackWhileBelow,
 sealedWhileBelow,originalTargetColumns:end[16],scope:'real shared-controller route via HCL1 live WASM only; no browser renderer'}));
