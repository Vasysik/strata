import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {validateMetadata,loadMaterialAtlas,uvOriginMeters,neutralAtlas,texturedAtlas,WIDTH,HEIGHT} from "./a02_materials.mjs";
const id = n => n.toString(16).padStart(64,"0");
const hash = a => createHash("sha256").update(a).digest("hex");
const expected={world:id(1),building:id(2),parcel:id(3),source_hash:id(4)};
const albedo=new Uint8Array(WIDTH*HEIGHT*4);
for(let i=3;i<albedo.length;i+=4) albedo[i]=255;
const roughness=new Uint8Array(WIDTH*HEIGHT);
const meta={...expected,schema:"strata-a06-atlas-v1",history:id(5),history_source:id(6),
  parcel_source:id(7),terrain_source:id(8),terrain_quality:0,width:WIDTH,height:HEIGHT,
  tile:64,gutter:2,stride:68,final_row:2,repeat_cm:100,visual_version:3,visual_slot:0,seed:"42",
  tiles:Array.from({length:6},(_,i)=>({id:i+1,x:i*68+2,y:138,width:64,height:64})),
  albedo:{path:"albedo.rgba",format:"rgba8-srgb",sha256:hash(albedo)},
  roughness:{path:"roughness.r8",format:"r8-linear",sha256:hash(roughness)}};
assert.equal(validateMetadata(meta,expected),meta);
assert.throws(()=>validateMetadata(meta,{...expected,world:id(9)}),/identity mismatch/);
assert.throws(()=>validateMetadata({...meta,tiles:[]},expected),/registry/);
assert.throws(()=>validateMetadata({...meta,seed:"18446744073709551616"},expected),/seed/);
assert.deepEqual(uvOriginMeters([-1,100,-101]),[.99,0,.99]);
const url="https://example.invalid/strata/experiments/a02/material-atlas.json";
const fetcher=async u=>new Response(u.pathname.endsWith(".json")?JSON.stringify(meta):
  u.pathname.endsWith(".rgba")?albedo:roughness);
const got=await loadMaterialAtlas(url,expected,fetcher);
assert.deepEqual(got.albedo,albedo);
assert.deepEqual(got.roughness,roughness);
const corrupt=albedo.slice();corrupt[0]=1;
await assert.rejects(loadMaterialAtlas(url,expected,async u=>u.pathname.endsWith(".rgba")?
  new Response(corrupt):fetcher(u)),/digest mismatch/);
await assert.rejects(loadMaterialAtlas(url,expected,async u=>u.pathname.endsWith(".r8")?
  new Response(new Uint8Array(HEIGHT*WIDTH+1)):fetcher(u)),/limit/);
const varied=got.albedo.slice();varied[(2*68+2)*WIDTH*4+2*4]=255;
const baseline=await neutralAtlas({...got,albedo:varied});
assert.equal(baseline.albedo[(2*68+2)*WIDTH*4+2*4],0);
assert.equal(varied[(2*68+2)*WIDTH*4+2*4],255);
assert.equal(baseline.row,2);
assert.equal(baseline.worldId,expected.world);
assert.equal(baseline.sourceHash,expected.source_hash);
assert.equal(texturedAtlas(got).worldId,expected.world);
assert.equal(texturedAtlas(got).sourceHash,expected.source_hash);
assert.equal(texturedAtlas(got).albedoSha256,meta.albedo.sha256);
console.log("A06 loader: identity, registry, seed, UV, byte digests, neutral baseline and negative cases passed");
