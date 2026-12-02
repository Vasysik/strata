import {readFile} from 'node:fs/promises';import {strict as assert} from 'node:assert';import {createHash} from 'node:crypto';
const [wasm,terrain,reserve,wide,receipt]=process.argv.slice(2);
if(!receipt)throw Error('usage: node test-east-live.mjs WASM TERRAIN RESERVE WIDE ELS2-NATIVE');
const t=JSON.parse(await readFile(terrain));const rec=t.chunks.find(q=>q.chunk.join()==='5,3');
const bytes=[Buffer.from(t.manifest_b64,'base64'),Buffer.from(rec.record_b64,'base64'),await readFile(reserve),await readFile(wide)];
const expected=JSON.parse(await readFile(receipt));
assert.equal(expected.status,'PASS');const wb=await readFile(wasm);
const u=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const pkt=(r,e,v,fields=bytes)=>Buffer.concat([Buffer.from('ELV2'),u(r),u(e),u(v),...fields.flatMap(b=>[u(b.length),b])]);
function eq(a,b){assert(Math.abs(a-b)<=1e-8,JSON.stringify({a,b}));}
async function run(entry,variant,routeCore=entry,overland=false){
 const {instance:{exports:e}}=await WebAssembly.instantiate(wb);
 const f=k=>e['a07_east_live_'+k];
 const read=()=>Array.from({length:17},(_,i)=>f('read')(i));
 function prep(b){const p=f('reserve')(b.length);assert(p>0);new Uint8Array(e.memory.buffer,p,b.length).set(b);return f('prepare')();}
 const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
 const reject=b=>assert.notEqual(prep(b),0);
 reject(pkt(0,entry,variant));reject(pkt(1,2,variant));reject(pkt(1,entry,3));
 if(entry===0&&variant===0&&!overland){
   for(const i of [0,1,2,3]){const t=bytes.map(x=>Buffer.from(x));t[i][62]^=1;reject(pkt(1,entry,variant,t));}
   reject(Buffer.concat([pkt(1,entry,variant),Buffer.from([0])]));
   const old=pkt(1,entry,variant);old.write('ELS2');reject(old);
 }
 assert.equal(prep(pkt(1,entry,variant)),0);assert.equal(f('validate')(1),0);
 assert.equal(f('commit')(1),0);assert.equal(read()[8],0);assert.notEqual(step(),0);
 assert.equal(f('rollback')(1),0);assert.equal(read()[8],0);
 reject(pkt(1,entry,variant));assert.equal(prep(pkt(2,entry,variant)),0);
 assert.equal(f('commit')(2),0);assert.equal(f('seal')(2),0);
 const start=read();assert.deepEqual(start.slice(8),[1,5,1307,3,variant,entry,1,variant===1?0:1,variant===2?0:1]);
 reject(pkt(3,1-entry,variant));reject(pkt(3,entry,(variant+1)%3));
 function walk(x,z,tol=.059,stopAtLeaf=false){
   let stalled=0;
   for(let j=0;j<2500;j++){
     const p=read(),dx=x-p[0],dz=z-p[2],d=Math.hypot(dx,dz);
     if(d<=tol&&p[3]===1){assert(!stopAtLeaf,'crossed real closed leaf');return p;}
     assert.equal(d<=tol?step():step(.58*dx/d,.58*dz/d),0);
     const q=read(),h=Math.hypot(q[0]-p[0],q[2]-p[2]),dy=Math.abs(q[1]-p[1]);
     assert(q[5]===p[5]+1&&q[6]===0&&q[7]===0&&h<=.065&&dy<=.321,
       'normal ELV2 body failed envelope '+JSON.stringify({x,z,p,q}));
     stalled=h<.0007&&dy<.0007?stalled+1:0;
     if(stalled===30){assert(stopAtLeaf,'unexpected physical blockage '+JSON.stringify({x,z,q}));return q;}
   }
   throw Error('ordinary ELV2 drive time bound');
 }
 const src=expected.actual_sections[routeCore];let sharedRoad=null;
 if(overland){
   const p=walk(590.75,329.05);
   assert(p[0]-start[0]>17.43&&p[14]===1&&p[13]===0);
   sharedRoad=p;
 }
 const xs=variant===0?src.open.reached:src.closed_front_only.reached;
 let rollbackOnStair=false;
 for(const q of xs){
   const p=walk(q.expected[0],q.expected[2]);
   if(!overland){
     q.feet.forEach((x,i)=>eq(x,p[i]));assert.equal(q.tick,p[5]);assert.equal(q.material,p[14]);
   }else{assert(Math.abs(p[1]-q.expected[1])<(q.role.includes('landing')||['living','kitchen'].includes(q.role)?.046:.34));}
   if(variant===0&&!rollbackOnStair&&q.role==='next-common-landing'&&p[1]>752.4){
    const before=read();
    assert.equal(prep(pkt(3,entry,variant)),0);assert.equal(f('commit')(3),0);
    assert.deepEqual(read(),before);assert.notEqual(step(),0);
    assert.equal(f('rollback')(3),0);assert.deepEqual(read(),before);
    reject(pkt(3,entry,variant));assert.equal(prep(pkt(4,entry,variant)),0);
    assert.equal(f('commit')(4),0);assert.deepEqual(read(),before);assert.equal(f('seal')(4),0);
    const after=read();assert.equal(after[4],4);after[4]=before[4];assert.deepEqual(after,before);
    rollbackOnStair=true;
   }
 }
 if(variant!==0){
   const v=src.closed_front_only;
   const p=walk(v.expected[0],v.expected[2],.059,true);
   v.feet.forEach((x,i)=>eq(x,p[i]));assert.equal(v.tick,p[5]);
 }
 if(variant===0){assert(rollbackOnStair);eq(read()[1],752.9401);}
 let joint=null;
 if(variant===0&&entry===0&&!overland){
   joint=walk(583,338.18,.059,true);
   eq(joint[0],581.2499);eq(joint[1],752.9401);
 }
 return {entry,variant,routeCore,overland,sharedRoad,start,stop:read(),checkpoints:xs.length,rollbackOnStair,joint};
}
const west=await run(0,0),east=await run(1,0),closedWest=await run(0,1),closedEast=await run(1,2),oneBody=await run(0,0,1,true);
console.log(JSON.stringify({status:'PASS',wasmSha256:createHash('sha256').update(wb).digest('hex'),west,east,
 closedWest,closedEast,oneBody,scope:'actual fixed two-entry East shared-controller and paired live ABI, not browser or dynamic'}));
