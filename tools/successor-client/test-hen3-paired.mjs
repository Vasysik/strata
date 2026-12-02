import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createPairedFront} from './historic-front-transaction.mjs';
const [wasm,terrain,base,over]=process.argv.slice(2);
const t=JSON.parse(await readFile(terrain)),house=JSON.parse(await readFile(over));
const {instance:{exports:e}}=await WebAssembly.instantiate(await readFile(wasm));
const ph=Object.fromEntries(Object.entries(e).filter(([n])=>n.startsWith('a07_hen3_')).map(([n,v])=>[n.slice(9),v]));
const r=ph.read,u32=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const tile=k=>Buffer.from(t.chunks.find(q=>q.chunk.join()===k).record_b64,'base64');
const b=Buffer.concat([Buffer.from('HEN3'),u32(1),u32(2),...[Buffer.from(t.manifest_b64,'base64'),tile('-11,5'),tile('-10,5'),await readFile(base),await readFile(over)].flatMap(b=>[u32(b.length),b])]);
const ptr=ph.reserve(b.length);new Uint8Array(e.memory.buffer,ptr,b.length).set(b);assert.equal(ph.prepare(),0);assert.equal(ph.commit(1),0);assert.equal(ph.seal(1),0);
let active={revision:1,west:-10},issued=1,actual,draw=false;
const renderer={
 async prepareScene({variant}){actual=variant;return {audit:{variant}};},
 commitSceneRetainingPrevious(){assert(draw);},
 sealRetainedScene(){assert(draw);},
};
const gate=createPairedFront({physics:ph,renderer,active:()=>active,replace:n=>{active=n;},
 reserveRevision:()=>++issued,async build(p,revision,v){return {...p,revision,spec:{variant:v}};},audit(n,a,{desired}){assert(a.variant===desired);},
 eligible:()=>true,pauseMotion(){},resumeMotion(){},pauseDraw(){draw=true;},resumeDraw(){draw=false;},isDisposed:()=>false,failClosed:e=>{throw e;}});
const go=(x,z)=>{for(let j=0;j<1000;j++){
 const dx=x-r(0),dz=z-r(2),d=Math.hypot(dx,dz);if(d<=.047)return;
 assert.equal(ph.advance(16666667n,.58*dx/d,.58*dz/d,0),0);
}throw Error('ordinary path failed');};
assert.equal(await gate.toggle(),false);
go(-991.2,512.49);go(-991.2,513.41);assert.equal(r(18),1);assert.equal(await gate.toggle(),true);assert.equal(draw,false);
assert.equal(actual,1);assert.equal(r(17),1);assert.equal(r(12),1); 
go(-991.2,512.49);go(-990.12,512.49);assert.equal(r(18),1);assert.equal(await gate.toggle(),true);assert.equal(r(17),2);assert.equal(r(12),2);
assert.equal(await gate.toggle(),true);assert.equal(r(17),3);assert.equal(r(12),1);
for(const [x,z] of [...house.stair_paths[0],...house.apartment_routes[1]['01-kitchen'].slice(1)])go(x/1e8,z/1e8);
assert(r(1)>770.6&&r(6)===0&&r(4)===4);
console.log('HEN3 paired browser adapter works against verified exact live physics, actual motion and three door commits; A02 stages are spies, not browser GPU proof');
