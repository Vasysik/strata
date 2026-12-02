// Verify A10 packet writer against the independent real A07 WASM pilot constructor.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const stage=pathToFileURL(resolve(process.argv[2])+'/'),actual=pathToFileURL(resolve(process.argv[3])+'/');
const wasm=await readFile(resolve(process.argv[4]));
const bytes=async n=>new Uint8Array(await readFile(new URL(n,actual)));
const {PILOT_PARCELS,decodePilotScene}=await import(new URL('render/successor-prism-render.mjs',stage));
const {buildAGS1}=await import(new URL('successor-prism-runtime.mjs',stage));
const parcels=[];
for(const parcel of Object.keys(PILOT_PARCELS))parcels.push({parcel,rawBytes:await bytes(parcel+'.json')});
const p=await decodePilotScene({terrainBody:await bytes('dev-terrain.json'),parcels});
const {instance}=await WebAssembly.instantiate(wasm,{});
const w=instance.exports,fn=n=>w['a07_successor_'+n];
const write=body=>{
 const ptr=fn('reserve')(body.length);
 assert(ptr>0);new Uint8Array(w.memory.buffer,ptr,body.length).set(body);
};
const read=()=>[0,1,2,3,4,5,6,7,8].map(n=>fn('read')(n));
const a=buildAGS1(p,1);
write(a);assert.equal(fn('prepare')(),0);assert.equal(fn('validate')(1),0);
assert.equal(fn('commit')(1),0);assert.equal(fn('read')(8),0);
assert.notEqual(fn('advance')(16666667n,1,0,0),0,'Unsealed physics must not accept movement');
assert.equal(fn('seal')(1),0);
const before=read();
assert.equal(before[4],1);assert.equal(before[6],0);assert.equal(before[8],1);
for(let i=0;i<60;i++)assert.equal(fn('advance')(16666667n,.97,.24,0),0);
const end=read();
assert(Math.hypot(end[0]-before[0],end[2]-before[2])>1,'Actual keyboard-equivalent movement');
assert.equal(end[6],0);
const bad=buildAGS1(p,2);bad[bad.length-10]^=1;write(bad);
assert.notEqual(fn('prepare')(),0);assert.deepEqual(read(),end,'Tamper cannot mutate committed pose');
console.log(JSON.stringify({actualSuccessorA07Wasm:true,packetBytes:a.length,poseBefore:before,poseAfter:end,
 rawParcelTamperRejected:true,gpuReadbackExecuted:false},null,2));
