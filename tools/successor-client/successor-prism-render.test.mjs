// Read exact input bytes and actual A02 renderer WASM; does not simulate a GPU audit.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const stage=pathToFileURL(resolve(process.argv[2])+'/'),actual=pathToFileURL(resolve(process.argv[3])+'/');
const bytes=async (n,base=actual)=>new Uint8Array(await readFile(new URL(n,base)));
const {projectScene}=await import(new URL('render/records.mjs',stage));
const {PILOT_PARCELS,decodePilotScene,pilotCatalog,expectedPilotGpu,verifyPilotGpuAudit}=await import(new URL('render/successor-prism-render.mjs',stage));
const parcels=[];
for(const parcel of Object.keys(PILOT_PARCELS))parcels.push({parcel,rawBytes:await bytes(parcel+'.json')});
const input={terrainBody:await bytes('dev-terrain.json'),parcels};
const {instance}=await WebAssembly.instantiate(await bytes('render/strata_a02.wasm',stage));
const w=instance.exports;
const projected=await projectScene(w,{successorPrism:input});
const baseline=await decodePilotScene(input),e=await expectedPilotGpu(projected),catalog=pilotCatalog(baseline);
assert.equal(projected.manifest.domain,'DEV-PRISM-v1');assert.equal(projected.manifest.terrainWorldId,catalog.terrainWorldId);
assert.equal(projected.chunks.filter(c=>c.kind===10).length,8);
const ranges=projected.chunks.filter(c=>c.kind==='successor-exterior');
assert.equal(ranges.length,2);
assert.equal(ranges.reduce((n,c)=>n+c.count/3,0),514);
assert.equal(e.batches.length,10);
assert.equal(e.materialPages.length,2);
assert.notEqual(e.materialPages[0].albedoSha256,e.materialPages[1].albedoSha256);
for(const c of ranges){
 const b=baseline.buildings.find(b=>b.parcel===c.parcel);
 const [x,z,y]=b.model.positions_xzy_cm[b.model.triangles_with_material[0][0]];
 const first=projected.verts.subarray(c.first*7,c.first*7+3);
 assert.deepEqual([...first],[Math.fround((x-Number(c.origin[0]))*.01),Math.fround(y*.01),Math.fround((z-Number(c.origin[2]))*.01)]);
}
const reversed=await projectScene(w,{successorPrism:{...input,parcels:[...parcels].reverse()}});
assert.deepEqual(await expectedPilotGpu(reversed),e);
const badTerrain=input.terrainBody.slice();badTerrain[10]^=1;
await assert.rejects(projectScene(w,{successorPrism:{...input,terrainBody:badTerrain}}),/verified bytes/);
const bad=parcels[0].rawBytes.slice();bad[10]^=1;
await assert.rejects(projectScene(w,{successorPrism:{...input,parcels:[{...parcels[0],rawBytes:bad},parcels[1]]}}),/body hash/);
assert.throws(()=>verifyPilotGpuAudit({},e,catalog),/No genuine/);
console.log(JSON.stringify({actualC1WasmRanges:8,nativeRawRanges:2,triangles:514,materialPageReceipts:e.materialPages,
 orderStable:true,tamperedTerrainRejected:true,tamperedParcelRejected:true,gpuReadbackExecuted:false},null,2));
