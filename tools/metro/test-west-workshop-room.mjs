import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {webcrypto} from "node:crypto";
import {loadWorkshop} from "./west-workshop-room.mjs";
if(!globalThis.crypto)globalThis.crypto=webcrypto;
const [src,payload]=await Promise.all(process.argv.slice(2).map(p=>readFile(p)));
const r=await loadWorkshop(src,payload),y=76514,P=(u,v)=>[-99643+u,43893.2-v,y];
const closed=r.current(), mouths={loading:[893,-75],service:[386,535],store:[1246,535]};
assert.equal(closed.meshes.length,5);assert.ok(Object.isFrozen(closed.meshes[0].positions_xzy_cm[0]));
for(const key of Object.keys(mouths)){
 const actor=P(...mouths[key]),before=r.current();
 assert.equal(r.toggle(key,P(893,1500)),"OUT_OF_REACH");
 assert.equal(r.toggle(key,key==="loading"?P(893,27):P(mouths[key][0],630)),"LEAF_SWEEP_OCCUPIED");
 const p=key==="loading"?P(890,27):P(mouths[key][0],630);
 assert.equal(r.toggle(key,actor,[[p[0]-25,p[1]-25,y,p[0]+25,p[1]+25,y+180]]),"LEAF_SWEEP_OCCUPIED");
 assert.equal(r.current(),before);assert.equal(r.toggle(key,actor),"OK");
 assert.equal(r.current().states[key],"open");assert.notEqual(r.current(),before);
 assert.equal(r.current().meshes[0],closed.meshes[0]);
 assert.ok(r.current().solids.find(o=>o.id===key+"-0"));
}
for(const [key,pose] of Object.entries(mouths))assert.equal(r.toggle(key,P(...pose)),"OK");
assert.equal(r.current(),closed);assert.equal(r.toggle("x",P(893,0)),"UNKNOWN_DOOR");
assert.equal(r.toggle("loading",[NaN,0,0]),"INVALID_POSE");
assert.equal(r.toggle("loading",P(893,-75),[[1,2]]),"INVALID_BODY");
await assert.rejects(loadWorkshop(src,Buffer.concat([payload,Buffer.from(" ")])),/WW1_SOURCE_MISMATCH/);
await assert.rejects(loadWorkshop(Buffer.from("{}"),payload),/WW1_SOURCE_MISMATCH/);
console.log("WW1 adapter PASS: authenticated source/fit, 3 independent open/close swaps, no in-sweep push or stale mutation, shared static meshes, no runtime admission.");

