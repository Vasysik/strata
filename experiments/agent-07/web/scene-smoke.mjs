// Synthetic ABI negative/positive tests, deliberately not S1 evidence.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createScenePhysics, packScene } from "./scene.mjs";
const id = n => n.toString(16).padStart(2,"0").repeat(32);
const scene = {
    worldId:id(1), origin:[0,0,0], horizontalLimit:1000000, verticalLimit:10000,
    spawn:[200,0,500], finalEpoch:6,
    plan:{worldId:id(1), sourceHash:id(2),origin:[0,0,0],
        components:[{id:id(3),material:1,min:[400,0,400],max:[420,300,600]}],
        portals:[{id:id(5),from:id(0),to:id(6),min:[250,0,450],max:[270,210,550],
            kind:1,blocked:false,waypoints:[[260,0,500]]}]},
    colliders:[{id:id(4),component:id(3),sourceHash:id(2),origin:[0,0,0],shape:0,
        min:[400,0,400],max:[420,300,600],vertices:[]}],
    tiles:[{worldId:id(1),sourceHash:id(9),chunk:[0,0],origin:[0,0,0],epoch:6,layer:1,
        stepCm:1000,material:3,heights:Array(121).fill(0)}]
};
const renderer = {worldId:id(1), planHash:id(2),tileHashes:{"0,0":id(9)}};
assert.ok(packScene(scene,renderer).length>1000);
const sim = await createScenePhysics(await readFile(process.argv[2]));
const initial = sim.load(scene,renderer);
assert.equal(initial.material,3);
assert.throws(()=>sim.load(scene,{...renderer,planHash:id(8)}),/error 3/);
assert.throws(()=>sim.load({...scene,tiles:[]},renderer),/error 6/);
assert.equal(sim.snapshot().tick,0n);
const events=[];
for(let i=0;i<120;i++){
    sim.advance(16666667,{focused:true,x:1,sprint:true,interact:i>=4});
    events.push(...sim.events());
}
const end=sim.snapshot();
assert.ok(end.pose.feet[0]>=360n && end.pose.feet[0]<=370n);
assert.equal(end.material,3);
assert.equal(end.recoveries,0n);
assert.ok(Math.abs(end.eye[1]-end.feet[1]-1.63)<1e-8);
assert.ok(events.some(e=>e.kind===1));
assert.ok(events.some(e=>e.kind===2));
assert.ok(events.some(e=>e.kind===3));
const paused=sim.advance(250000000,{focused:false,x:1,sprint:true});
assert.equal(paused.tick,end.tick);
assert.deepEqual(paused.feet,end.feet);
console.log("A07 external scene ABI synthetic smoke passed");
