// Real packaged A07 WASM and source catalog; no synthetic scene or position setter.
import fs from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
import assert from 'node:assert/strict';
const site=path.resolve(process.argv[2]);
const read=async n=>JSON.parse(await fs.readFile(path.join(site,n),'utf8'));
const physics=await read('physics.json'),build=await read('build.json');
const {createScenePhysics}=await import(pathToFileURL(path.join(site,'physics/scene.mjs')));
const sim=await createScenePhysics(await fs.readFile(path.join(site,'physics/strata_a07_controller.wasm')));
const initial=sim.load(physics,{worldId:build.world_id,planHash:build.plan_hash,tileHashes:build.sourceCatalog});
assert.equal(initial.recoveries,0n);
let s=initial;
for(let i=0;i<60;i++)s=sim.advance(16666667,{focused:true,x:1,z:0,yaw:0,pitch:0});
assert(s.pose && s.pose.tick>initial.tick);
assert(s.pose.feet.some((v,i)=>v!==initial.pose.feet[i]));
assert.equal(s.recoveries,0n);assert.equal(s.droppedEvents,0n);
console.log(JSON.stringify({world:build.world_id,start:initial.pose,end:s.pose},(_,v)=>typeof v==='bigint'?v.toString():v));
