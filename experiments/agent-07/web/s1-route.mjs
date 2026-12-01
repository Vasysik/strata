// Run actual exported S1 scene and independently reported A02 source catalog.
// node web/s1-route.mjs WASM scene.json renderer-sources.json route.json output-dir
import { readFile, mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { createScenePhysics, walkRoute } from "./scene.mjs";
const [wasm, sceneFile, rendererFile, routeFile, out] = process.argv.slice(2);
if (!out) throw Error("expected WASM, scene, renderer sources, route, output directory");
const json = async name => JSON.parse(await readFile(name, "utf8"));
const [scene, renderer, checkpoints] = await Promise.all([json(sceneFile),json(rendererFile),json(routeFile)]);
if (!Array.isArray(checkpoints) || checkpoints.length < 4) throw Error("missing producer route");
const phases = new Set(checkpoints.map(p => p.phase));
for (const phase of ["street","entry","stairs","apartment","return"]) {
    if (!phases.has(phase)) throw Error("missing route phase " + phase);
}
if (!checkpoints.at(-1).strict || checkpoints.at(-1).phase !== "return") throw Error("missing strict final return");
const sim = await createScenePhysics(await readFile(wasm));
sim.load(scene, renderer);
const result = walkRoute(sim, scene.origin, checkpoints);
await mkdir(out, {recursive:true});
await writeFile(join(out,"a07-s1-route.csv"),result.csv);
const {csv, ...summary} = result;
summary.worldId = scene.worldId; summary.sourceHash = scene.plan.sourceHash;
summary.tileHashes = scene.tiles.map(t => t.sourceHash);
await writeFile(join(out,"a07-s1-result.json"),JSON.stringify(summary, (_,v) => typeof v === "bigint" ? v.toString() : v, 2));
if (!result.ok) throw Error(result.reason);
console.log("A07 route passed:", result.reached, "waypoints");
