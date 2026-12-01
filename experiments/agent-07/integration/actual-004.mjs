// Pack the exact A05 transfer DTO; native CPU catalog is NOT a GPU receipt.
import { readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { packScene, createScenePhysics } from "../web/scene.mjs";
const [dir,out,oldWasm] = process.argv.slice(2);
const json = async name => JSON.parse(await readFile(join(dir,name),"utf8"));
const [scene,catalog,route] = await Promise.all([json("physics-scene.json"),json("renderer-sources-native.json"),json("route.json")]);
if (scene.worldId !== "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b" ||
    scene.plan.sourceHash !== "5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1" ||
    scene.tiles.length !== 4 || scene.colliders.length !== 1196 || route.length !== 544) throw Error("not frozen actual 004");
await writeFile(join(out,"scene.as07"),packScene(scene,catalog));
let phase="", index=0;
const rows=route.map(p=>{
    if(p.phase!==phase){phase=p.phase;index=0;}
    return [phase,index++,...p.feet.map((v,k)=>String(BigInt(v)-BigInt(scene.origin[k]))),p.strict?1:0].join(",");
});
await writeFile(join(out,"route.csv"),rows.join("\n")+"\n");
if(oldWasm){
    const old=await createScenePhysics(await readFile(oldWasm));
    let err;
    try{old.load(scene,catalog);}catch(e){err=e;}
    if(!err||!/error 2/.test(String(err)))throw Error("accepted WASM did not reproduce Bounds: "+err);
    console.log("accepted WASM full scene reproduced:",String(err));
}
