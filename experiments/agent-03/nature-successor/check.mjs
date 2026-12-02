import fs from "node:fs";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {openNatureRegions} from "./nature-regions.mjs";
const dir=process.argv[2],seed=Uint8Array.from({length:32},(_,i)=>i);
const context=createHash("sha256").update("STRATA/a03-nature-dev/v1\0").update(seed).digest("hex");
const provider=await openNatureRegions(fs.readFileSync(dir+"/nature_wasm.wasm"),seed,context);
let hash={};
const list=[[-1,0,0],[0,0,0],[15,-1,0],[16,-1,0],[-1,0,1],[0,0,2]];
for (const [x,z,l] of [...list].reverse()){
    const k=[x,z,l].join("_"),a=provider.region(x,z,l);
    assert.deepEqual(Buffer.from(a.bytes),fs.readFileSync(dir+"/"+k+".bin"));
    hash[k]=createHash("sha256").update(a.bytes).digest("hex");
    if(l===0){assert.deepEqual(Buffer.from(a.waterBytes),fs.readFileSync(dir+"/"+k+".bin.water.json"));const g=JSON.parse(new TextDecoder().decode(a.waterBytes));assert(g.triangles.length>0&&g.channel_edges.length>0);}
    else assert.equal(a.waterBytes,null);
}
for(const [x,z] of [[-1,0],[15,-1]]){
    const a=provider.region(x,z),b=provider.region(x+1,z);
    for(let i=0;i<41;i++)assert.deepEqual(a.cell(i*41+40),b.cell(i*41));
}
assert.throws(()=>provider.region(2147483647,0));
assert.throws(()=>provider.region(0,0,3));
const wrong=await openNatureRegions(fs.readFileSync(dir+"/nature_wasm.wasm"),seed,"0".repeat(64));
assert.throws(()=>wrong.region(0,0));
fs.writeFileSync(dir+"/wasm-hashes.json",JSON.stringify(hash,null,2)+"\n");
console.log(JSON.stringify({context,regions:Object.keys(hash).length,wasmNativeByteEquality:true,negativeTests:3,seamSamples:82}));
