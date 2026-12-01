// Independent A00 check of frozen real 004 scene using the reviewed A07 bridge.
// No scene construction, geometry edits, spawn override or alternative physics.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";

const [building, bridge, wasm, wasmDigest, mode, output] = process.argv.slice(2);
assert(building && bridge && wasm && output && /^[0-9a-f]{64}$/.test(wasmDigest ?? ""));
assert(["baseline", "successor"].includes(mode));
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
function verified(path, digest) {
    const bytes = readFileSync(path);
    assert.equal(hash(bytes), digest, path);
    return bytes;
}
const scene = JSON.parse(verified(join(building, "physics-scene.json"),
    "dc02a6022a4b9971466b76b1785fb26c1ad23ccf9dec4bebf5511b7e61dfa785"));
const catalog = JSON.parse(verified(join(building, "renderer-sources-native.json"),
    "bdad993cd580257b475e783dbaee042f057f9b539297a6624e2893dfd14a289d"));
const route = JSON.parse(verified(join(building, "route.json"),
    "fb6274c7897181030e703d278af514c3649bee2a8be1b203f00a1e54ff6c1eff"));
assert.equal(route.length, 544);
const world = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b";
assert.equal(scene.worldId, world);
assert.equal(catalog.worldId, world);
assert.deepEqual(scene.spawn, [25000,24540,175000]);
assert.deepEqual(scene.origin, [49200,24370,175700]);
verified(bridge, "a121c95370c83022b6c6235b7f143c754d777ea270cd96a5db04f0e3529db765");
const {packScene, createScenePhysics, walkRoute} = await import(pathToFileURL(resolve(bridge)).href);
const packet = packScene(scene,catalog);
assert.equal(packet.length,335500);
assert.equal(hash(packet),"65ef09e7b288a8101e97e1ba454cccab0c2148111d4729393c530cc865fe6605");
const bytes = verified(wasm,wasmDigest);
const sim = await createScenePhysics(bytes);
mkdirSync(output,{recursive:false});
const receipt = {world,wasmDigest,packetBytes:packet.length,packetSha256:hash(packet),mode,
    catalog:"native source catalog; not GPU evidence",routeAccepted:false};
const save = () => writeFileSync(join(output,"receipt.json"),
    JSON.stringify(receipt,(_,v)=>typeof v==="bigint"?v.toString():v,2)+"\n");
if (mode==="baseline") {
    assert.equal(wasmDigest,"634d084897a911de10891170acc11ea64682d01c613bae51dbf93c41d86215d5");
    assert.throws(()=>sim.load(scene,catalog),/^Error: load: A07 error 2$/);
    receipt.expectedRejection=true;
    save();
    console.log("PASS actual frozen baseline rejection");
} else {
    assert.notEqual(wasmDigest,"634d084897a911de10891170acc11ea64682d01c613bae51dbf93c41d86215d5");
    try {
        const start = sim.load(scene,catalog);
        const anchor = scene.spawn.map((v,i)=>(v-scene.origin[i])/100);
        const delta = start.feet.map((v,i)=>v-anchor[i]);
        receipt.start={anchor,feet:start.feet,delta,distance:Math.hypot(...delta),
            horizontal:Math.hypot(delta[0],delta[2]),vertical:Math.abs(delta[1]),
            grounded:start.grounded,tick:start.tick,recoveries:start.recoveries};
        assert(start.grounded && start.tick===0n && start.recoveries===0n);
        assert(receipt.start.distance<=0.5 && receipt.start.horizontal<=0.10 &&
            receipt.start.vertical<=0.20);
        receipt.spawnPass=true;
        const result = walkRoute(sim,scene.origin,route);
        writeFileSync(join(output,"route.csv"),result.csv);
        receipt.routeAccepted=result.ok;
        receipt.reached=result.reached;
        receipt.reason=result.reason;
        receipt.last=result.last;
        assert(result.last.recoveries===0n);
        assert(result.ok && result.reached===route.length,result.reason);
    } catch (e) {
        receipt.error=String(e);
        throw e;
    } finally { save(); }
}
