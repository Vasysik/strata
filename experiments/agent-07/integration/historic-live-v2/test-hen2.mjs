import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
const [wasm,terrain,b,o,receipt]=process.argv.slice(2);
if(!receipt)throw Error('usage: node test-hen2.mjs WASM CARRIER BASE OVERLAY HEN1-native.json');
const t=JSON.parse(await readFile(terrain));
const rec=k=>Buffer.from(t.chunks.find(c=>c.chunk.join()===k).record_b64,'base64');
const v=[Buffer.from(t.manifest_b64,'base64'),rec('-11,5'),rec('-10,5'),await readFile(b),await readFile(o)];
const wb=await readFile(wasm);
const n=await readFile(receipt).then(JSON.parse);
assert.equal(n.status,'PASS');assert.equal(n.open.reached.length,51);assert(n.closed_leaf_physical_denial);
const be=i=>{const b=Buffer.alloc(4);b.writeUInt32LE(i);return b;};
const pkt=(r,state,a=v)=>Buffer.concat([Buffer.from('HEN2'),be(r),be(state),...a.flatMap(b=>[be(b.length),b])]);
function close(a,b){assert(Math.abs(a-b)<1e-8,JSON.stringify({a,b}));}
async function run(variant){
 const {instance:{exports:e}}=await WebAssembly.instantiate(wb);
 const f=k=>e['a07_hen2_'+k];
 const read=()=>Array.from({length:17},(_,i)=>f('read')(i));
 function prep(b){const p=f('reserve')(b.length);assert(p>0);new Uint8Array(e.memory.buffer,p,b.length).set(b);return f('prepare')();}
 const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
 assert.notEqual(prep(pkt(0,variant)),0);
 assert.notEqual(prep(pkt(1,3)),0);
 for(const i of [0,1,2,3,4]){
   const bad=v.map(x=>Buffer.from(x));bad[i][75]^=1;assert.notEqual(prep(pkt(1,variant,bad)),0);
 }
 assert.notEqual(prep(Buffer.concat([pkt(1,variant),Buffer.from([0])])),0);
 assert.equal(prep(pkt(1,variant)),0);assert.equal(f('validate')(1),0);assert.equal(f('commit')(1),0);
 assert.equal(read()[8],0);assert.notEqual(step(),0);assert.equal(f('rollback')(1),0);assert.equal(read()[8],0);
 assert.notEqual(prep(pkt(1,variant)),0);assert.equal(prep(pkt(2,variant)),0);
 assert.equal(f('commit')(2),0);assert.equal(f('seal')(2),0);
 const start=read();
 assert.deepEqual(start.slice(8),[1,-10,253,5,variant,2,125,16,1]);
 assert.notEqual(prep(pkt(3,3-variant)),0,'near source packet changed fixed door state');
 let changed=false,stalledReceipt=null;
 const visited=[];
 for(const w of n.open.reached){
  let done=false,stopped=0,stalled=false;
  for(let i=0;i<1500;i++){
   const p=read(),dx=w.target[0]-p[0],dz=w.target[2]-p[2],d=Math.hypot(dx,dz);
   if(d<=.062&&p[3]===1){
    w.feet.forEach((x,i)=>close(x,p[i]));assert.equal(w.tick,p[5]);assert.equal(w.material,p[16]);visited.push(w);done=true;break;
   }
   const x=d<=.062?0:.58*dx/d,z=d<=.062?0:.58*dz/d;
   assert.equal(step(x,z),0);
   const q=read(),h=Math.hypot(q[0]-p[0],q[2]-p[2]),dy=Math.abs(q[1]-p[1]);
   assert(q[5]===p[5]+1&&q[6]===0&&q[7]===0&&h<=.065&&dy<=.321);
   stopped=h<.0007&&dy<.0007?stopped+1:0;
   if(stopped===30&&variant===2){
    assert.equal(w.index,n.closed_front_only.index);assert.equal(q[5],n.closed_front_only.tick);
    n.closed_front_only.feet.forEach((x,i)=>close(x,q[i]));stalledReceipt=q;stalled=true;break;
   }
  }
  if(stalled)break;
  assert(done,'ordinary physical waypoint failed '+JSON.stringify(w));
  if(variant===1&&!changed&&w.index>=30){
   const old=read();assert.equal(prep(pkt(3,variant)),0);assert.equal(f('validate')(3),0);
   assert.equal(f('commit')(3),0);assert.deepEqual(read(),old);assert.notEqual(step(),0);
   assert.equal(f('rollback')(3),0);assert.deepEqual(read(),old);
   assert.notEqual(prep(pkt(3,variant)),0,'rollback revision accepted');
   assert.equal(prep(pkt(4,variant)),0);assert.equal(f('commit')(4),0);
   assert.deepEqual(read(),old);assert.equal(f('seal')(4),0);
   const q=read();assert.equal(q[4],4);q[4]=old[4];assert.deepEqual(q,old);changed=true;
  }
 }
 if(variant===2){assert(stalledReceipt);assert.equal(visited.length,22);}
 if(variant===1){assert.equal(visited.length,51);assert(changed);assert.equal(read()[5],1088);}
 return {variant,start,end:read(),checks:visited.length,rollbackOnStair:changed,authoredClosedContact:stalledReceipt&&n.closed_leaf_contact_m};
}
console.log(JSON.stringify({status:'PASS',wasmSha256:createHash('sha256').update(wb).digest('hex'),open:await run(1),closed:await run(2),
 scope:'actual fixed-state HEN2 WASM ABI; no browser or dynamic exterior leaf'}));
