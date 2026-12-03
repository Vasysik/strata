import {readFile,writeFile,mkdir} from "node:fs/promises";
import {join} from "node:path";
import {runActualRegression,runUnitStreaming} from "../web/district-regression.mjs";
const [wasm,acceptedWasm,building,gpu,out]=process.argv.slice(2);
const source=await readFile(wasm);
const json=async path=>JSON.parse(await readFile(path,"utf8"));
const scene=await json(join(building,"physics-scene.json")),route=await json(join(building,"route.json"));
const catalog=await json(gpu);
const unit=await runUnitStreaming(source);
const result=await runActualRegression(scene,catalog,route,source,await readFile(acceptedWasm));
await mkdir(out,{recursive:true});
await writeFile(join(out,"route.csv"),result.csv);
await writeFile(join(out,"timings.json"),JSON.stringify(result.timings,null,2)+"\n");
await writeFile(join(out,"legacy.as07"),Uint8Array.from(result.legacyPacket));
const switchRows=[];
for(const packet of result.packets){
    const name="window-"+packet.revision+".as07";
    await writeFile(join(out,name),Uint8Array.from(packet.bytes));
    switchRows.push([packet.tick,name].join(","));
}
await writeFile(join(out,"switches.csv"),switchRows.join("\n")+"\n");
await writeFile(join(out,"result.json"),JSON.stringify({...result.result,unit},null,2)+"\n");
console.log(JSON.stringify({...result.result,unit}));
