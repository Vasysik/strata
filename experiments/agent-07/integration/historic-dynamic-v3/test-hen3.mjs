import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
const [wasm,terrain,base,over]=process.argv.slice(2);
if(!over)throw Error('usage: node test-hen3.mjs WASM CARRIER BASE HOUSE');
const t=JSON.parse(await readFile(terrain));const o=await readFile(over);const h=JSON.parse(o);
const rec=k=>Buffer.from(t.chunks.find(x=>x.chunk.join()===k).record_b64,'base64');
const inputs=[Buffer.from(t.manifest_b64,'base64'),rec('-11,5'),rec('-10,5'),await readFile(base),o];
const wb=await readFile(wasm);
const {instance:{exports:e}}=await WebAssembly.instantiate(wb);const f=k=>e['a07_hen3_'+k];
const u=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const pkt=(r,v,bs=inputs)=>Buffer.concat([Buffer.from('HEN3'),u(r),u(v),...bs.flatMap(b=>[u(b.length),b])]);
function prepare(b){const p=f('reserve')(b.length);assert(p>0);new Uint8Array(e.memory.buffer,p,b.length).set(b);return f('prepare')();}
const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
const live=()=>Array.from({length:23},(_,i)=>f('read')(i));
const sealed=()=>live().filter((_,i)=>i!==18);
const eligible=()=>f('read')(18);
const intent=(r,n,v)=>f('door_prepare')(r,n,v);
const ctr=v=>v===1?[-991.1384,768.87,511.98]:[-990.6284,768.87,512.49];
function near(a,b){assert(Math.abs(a-b)<1e-8,JSON.stringify({a,b}));}
function go(x,z,blocked=false){
 let stall=0;
 for(let i=0;i<1800;i++){
  const p=live(),dx=x-p[0],dz=z-p[2],d=Math.hypot(dx,dz);
  if(d<=.052&&p[3]===1){assert(!blocked,'walked through exact closed historical leaf');return p;}
  const s=d<=.052?0:.58;
  assert.equal(step(d===0?0:s*dx/d,d===0?0:s*dz/d),0);
  const q=live(),h=Math.hypot(q[0]-p[0],q[2]-p[2]),dy=Math.abs(q[1]-p[1]);
  assert(q[5]===p[5]+1&&q[6]===0&&q[7]===0&&h<=.065&&dy<=.321);
  stall=h<.0007&&dy<.0007?stall+1:0;
  if(stall===30){assert(blocked,'route actually blocked '+JSON.stringify({q,x,z}));return q;}
 }
 throw Error('fixed step route exhausted');
}
const wrongMagic=pkt(1,2);wrongMagic.write('HEN2');assert.notEqual(prepare(wrongMagic),0);
assert.notEqual(prepare(pkt(0,2)),0);assert.notEqual(prepare(pkt(1,3)),0);
for(const i of [0,1,2,3,4]){
 const b=inputs.map(x=>Buffer.from(x));b[i][70]^=1;assert.notEqual(prepare(pkt(1,2,b)),0);
}
assert.notEqual(prepare(Buffer.concat([pkt(1,2),Buffer.from([0])])),0);
assert.equal(prepare(pkt(1,2)),0);assert.equal(f('commit')(1),0);assert.equal(live()[8],0);assert.notEqual(step(),0);
assert.equal(f('seal')(1),0);
ctr(2).forEach((x,i)=>near(x,live()[19+i]));
assert.equal(eligible(),2);assert.equal(intent(2,1,1),2);assert.equal(f('door_error')(),2);
const closedPhysical=go(-990.32,512.49,true);
near(closedPhysical[0],-990.9485);assert.equal(eligible(),3);assert.equal(intent(2,1,1),3);
go(-991.20,512.49);
const external=go(-991.20,513.41);
assert.equal(eligible(),1,'actual outward off-sweep exterior eye has no clear interaction ray');
const before=sealed();
assert.equal(intent(2,1,1),0);assert.equal(eligible(),0);assert.notEqual(step(.58,0),0);
assert.equal(f('validate')(2),0);assert.equal(f('commit')(2),0);assert.deepEqual(sealed(),before);
assert.equal(f('rollback')(2),0);assert.deepEqual(sealed(),before);
assert.equal(intent(3,1,1),4);
assert.notEqual(prepare(pkt(3,1)),0,'ordinary packet changed only authorized live leaf');
function publish(r,n,v){
 const a=sealed();
 assert.equal(intent(r,n,v),0);assert.deepEqual(sealed(),a);
 assert.equal(f('validate')(r),0);assert.equal(f('commit')(r),0);assert.deepEqual(sealed(),a);
 assert.notEqual(step(),0);assert.equal(f('seal')(r),0);
 const b=live();
 assert.deepEqual(b.slice(0,4),a.slice(0,4));assert.deepEqual(b.slice(5,12),a.slice(5,12));
 assert.equal(b[4],r);assert.equal(b[12],v);assert.equal(b[17],n);
 ctr(v).forEach((x,i)=>near(x,b[19+i]));
 return b;
}
const exteriorOpen=publish(3,2,1);
const bodyInOpenSweep=go(-991.20,512.49);
const stillOpen=sealed();
assert.equal(eligible(),3);
assert.equal(intent(4,3,2),3,'historic exterior closed onto moving player intersecting full swing');
assert.deepEqual(sealed(),stillOpen,'refused intersecting close changed the exact pose or leaf');

for(const p of h.street_route.slice(-3))go(p[0]/1e8,p[1]/1e8);
const internal=go(-990.12,512.49);
assert.equal(eligible(),1,'actual inside eye must see open leaf and clear sweep');
const interiorClosed=publish(4,3,2);
const stoppedInside=go(-991.1,512.49,true);
near(stoppedInside[0],-990.3083);
// Closed front's inside face is the guard's positive X edge, not the
// outward swept side. Contact skin leaves this body clear, as expected.
assert.equal(eligible(),1);
go(-990.12,512.49);
assert.equal(eligible(),1,'actual inside eye must see closed door');
const interiorReopen=publish(5,4,1);
const q=h.stair_paths[0],room=h.apartment_routes[1]['01-kitchen'];
for(const p of [...q,...room.slice(1)])go(p[0]/1e8,p[1]/1e8);
const end=live();
assert(end[3]===1&&end[6]===0);near(end[1],770.6501);
console.log(JSON.stringify({status:'PASS',sha:createHash('sha256').update(wb).digest('hex'),closedPhysical,
 external,exteriorOpen,bodyInOpenSweep,internal,interiorClosed,stoppedInside,interiorReopen,end,
 scope:'actual street-to-upper route through source dynamic exterior door, native caller vision ray; no browser or visible animation'}));
