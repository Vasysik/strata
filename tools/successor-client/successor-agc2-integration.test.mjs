// Actual sources requested lazily from the local pinned native producer.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const stage=pathToFileURL(resolve(process.argv[2])+'/'),url=process.argv[3];
const {openClusterSource,verifyClusterWindow,agc2Packet}=await import(new URL('successor-agc2-source.mjs',stage));
const {projectScene}=await import(new URL('render/records.mjs',stage));
const {expectedClusterGpu}=await import(new URL('render/successor-agc2-render.mjs',stage));
const bytes=async p=>new Uint8Array(await readFile(new URL(p,stage)));
const [{instance:{exports:a02}},{instance:{exports:w}},source]=await Promise.all([
 WebAssembly.instantiate(await bytes('render/strata_a02.wasm'),{}),
 WebAssembly.instantiate(await bytes('successor-input/agc2.wasm'),{}),openClusterSource({baseURL:url})]);
const fn=n=>w['a07_cluster_'+n],call=(n,...a)=>assert.equal(fn(n)(...a),0,n);
const read=()=>Array.from({length:11},(_,i)=>fn('read')(i)),pose=x=>[...x.slice(0,4),...x.slice(5,7)];
async function stageWindow(west,rev){
 const input=await source.window(west);
 const body=await verifyClusterWindow(input);
 const render=await projectScene(a02,{successorCluster:input});
 const e=await expectedClusterGpu(render);
 assert.equal(e.batches.filter(b=>b.kind===10).length,4);
 assert.equal(e.batches.filter(b=>b.kind==='successor-exterior').length,body.buildings.length);
 assert.equal(e.materialPages.length,body.buildings.length);
 const p=agc2Packet(body,rev),ptr=fn('reserve')(p.length);
 assert(ptr>0);new Uint8Array(w.memory.buffer,ptr,p.length).set(p);call('prepare');call('validate',rev);
 return {body,input,render:e,packetSize:p.length};
}
const west=await stageWindow(-11,1);
assert.equal(west.body.buildings.length,23);assert.equal(source.stats().loads,23,'No up-front whole cluster fetch');
call('commit',1);call('seal',1);
const start=read();
for(let i=0;i<300&&read()[0]<-996.7;i++)call('advance',16_666_667n,.97,.24,0);
const before=read();
assert(before[0]>=-996.7&&before[6]===0&&before[9]===-11);
const mid=await stageWindow(-10,2);
assert.equal(mid.body.buildings.length,22);assert.equal(source.stats().loads,36,'Reuse overlapping 9 actual bodies');
call('commit',2);assert.deepEqual(pose(read()),pose(before));call('seal',2);
const after=read();
assert.deepEqual(pose(after),pose(before));
assert.equal(after[9],-10);assert.equal(after[6],0);
for(let i=0;i<60;i++)call('advance',16_666_667n,.97,.24,0);
const next=read();assert(next[0]>after[0]&&next[6]===0);
const bad=mid.input.parcelBodies[0].rawBytes;bad[7]^=1;
await assert.rejects(projectScene(a02,{successorCluster:mid.input}),/raw parcel body mismatch/);
console.log(JSON.stringify({westParcels:23,middleParcels:22,sourceFetches:source.stats().loads,
 westTriangles:west.render.batches.filter(b=>b.kind==='successor-exterior').reduce((n,b)=>n+b.count/3,0),
 midTriangles:mid.render.batches.filter(b=>b.kind==='successor-exterior').reduce((n,b)=>n+b.count/3,0),
 startX:start[0],overlapX:before[0],afterX:next[0],poseAtSwitchByteExact:true,actualGPUDrawTested:false},null,2));
