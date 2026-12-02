import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const stage=pathToFileURL(resolve(process.argv[2])+'/'),baseURL=process.argv[3];
const {openEnsembleSource,verifyEnsembleWindow,ensemblePacket}=await import(new URL('successor-ensemble-source.mjs',stage));
const {projectScene}=await import(new URL('render/records.mjs',stage));
const {expectedEnsembleGpu}=await import(new URL('render/successor-ensemble-render.mjs',stage));
const {STREET_SHA}=await import(new URL("render/successor-ensemble-street.mjs",stage));
const {exactRead,sha}=await import(new URL("successor-agc2-source.mjs",stage));
const streetBytes=await exactRead(new URL("successor-input/street-rational.json",baseURL),32000,STREET_SHA);
const bytes=async p=>new Uint8Array(await readFile(new URL(p,stage)));
const windows={'-11':{x0:-1100,x1:-970,count:23,tiles:4},'-10':{x0:-1000,x1:-880,count:22,tiles:5},'-9':{x0:-900,x1:-700,count:4,tiles:5}};
const pins={schema:'strata-a10-agc3-ensemble-local-v1',terrainSha256:'67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c',
 indexSha256:'188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3',
 receiptSha256:'78720d73571b06d2bb21b2455150daae8f7bc8f2be14efd246cba3248e35763d',windows};
const [{instance:{exports:a02}},source]=await Promise.all([
 WebAssembly.instantiate(await bytes('render/strata_a02.wasm'),{}),openEnsembleSource({baseURL,pins})]);
for(const [west,entryCode] of [[-11,0],[-10,1],[-9,2]]){
 const input=await source.window(west),body=await verifyEnsembleWindow(input,pins);
 const base=await expectedEnsembleGpu(await projectScene(a02,{successorEnsemble:{input,pins}}));
 const gpu=await expectedEnsembleGpu(await projectScene(a02,{successorEnsemble:{input,pins,streetBytes}}));
 const road=gpu.batches.filter(c=>c.kind==="road");
 assert.deepEqual(gpu.batches.filter(c=>c.kind!=="road"),base.batches);
 assert.equal(road.reduce((n,c)=>n+c.count/3,0),{"-11":153,"-10":177,"-9":133}[String(west)]);
 assert(road.every(c=>body.tiles.some(t=>t.sourceHash===c.terrainHash)));
 const tower=body.buildings.find(b=>b.parcel.startsWith('6fed7568'));
 const civic=body.buildings.find(b=>b.type==='civic_access_draft_v1');
 const raw=ensemblePacket(body,entryCode+1,pins,entryCode);
 assert.equal(new DataView(raw.buffer).getUint32(112,true),entryCode);
 assert.equal(gpu.batches.filter(b=>b.kind===10).length,windows[west].tiles);
 assert.equal(gpu.batches.filter(b=>b.kind==='successor-exterior').length,windows[west].count);
 if(civic)assert.equal(civic.sourceHash,'4c41938688561ff2e901ccc488a0c14a3f97d4242ccf2a74e937d1be0a706f4e');
 if(tower)assert(tower.sourceHash.startsWith('2c61c0e0'));
 console.log({window:west,civic:!!civic,tower:!!tower,tiles:body.tiles.length,lots:body.buildings.length,
  triangles:gpu.batches.reduce((n,b)=>n+b.count/3,0),packetBytes:raw.byteLength,loads:source.stats().loads});
}
