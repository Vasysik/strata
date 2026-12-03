import fs from 'node:fs/promises';import {createHash} from 'node:crypto';import assert from 'node:assert/strict';import {pathToFileURL} from 'node:url';import path from 'node:path';
const [base]=process.argv.slice(2),u=n=>pathToFileURL(path.resolve(base,'region',n)), file=async n=>new Uint8Array(await fs.readFile(u(n)));
const {openGroundRegions}=await import(u('region-ground.mjs'));const {compileTrustedPair}=await import(u('admission.mjs'));
globalThis.self={};const {homePacket}=await import(u('region-worker.mjs'));
const a=await openGroundRegions(await file('nature.wasm')),h=await a.request(3,4),home=homePacket(h),pos=await a.request(4,4),ad=compileTrustedPair(h,pos,0,9,3);
const bin=await file('controller.wasm'),e=(await WebAssembly.instantiate(bin)).instance.exports;
function put(a){const ptr=e.rgw_buffer(a.length);assert.ok(ptr>0);new Uint8Array(e.memory.buffer,ptr,a.length).set(a)}
const snap=()=>Array.from({length:8},(_,i)=>e.rgw_sample(i));const hash=b=>createHash('sha256').update(b).digest('hex');
assert.throws(()=>homePacket({...h,waterSha256:pos.waterSha256}));put(home);assert.equal(e.rgw_open(),0);
const first=snap();assert.equal(e.rgw_switch(1),1);assert.deepEqual(snap(),first);
let log=[],before;const record=()=>log.push(...snap());
function go(dir,goal){while(dir*(goal-snap()[0])>0){assert.equal(e.rgw_walk(dir,0),0);record();}}
go(1,-120);before=snap();
for(const [byte,code] of [[0,1],[7,1],[68+20+32*10,2],[20+53860+68,4]]){
 const bad=ad.packet.slice();bad[byte]^=1;put(bad);assert.equal(e.rgx_attach(),code);assert.deepEqual(snap(),before);
}
put(ad.packet);assert.equal(e.rgx_attach(),0);assert.deepEqual(snap().slice(0,7),before.slice(0,7));record();assert.equal(e.rgx_attach(),9);
go(1,120);assert.equal(e.rgw_switch(2),0);record();go(1,290);go(-1,120);assert.equal(e.rgw_switch(1),0);record();go(-1,-120);assert.equal(e.rgw_switch(0),0);record();go(-1,-290);
const bytes=Buffer.alloc(log.length*8);log.forEach((v,i)=>bytes.writeDoubleLE(v,i*8));assert.equal(hash(bytes),'6718e90ae841535739336aea5a807b6e932d0bdf47b6a1054527f38ade05c208');
console.log(JSON.stringify({nativeBitwiseTrace:hash(bytes),packetSha256:hash(ad.packet),homePacketBytes:home.length,neighborNotPresent:home.length<ad.packet.length,corruptPacketsAtomic:4,ticks:snap()[3],recovery:snap()[4]}));

