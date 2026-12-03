// A00 independent local audit of exact producer artifacts; Node, not live GPU.
// Copy this file to the fresh stage produced by candidate-intake.py and run node.
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {openWorldRuntime,createChunkStream} from './terrain/world-stream.mjs';
import {openTerrainPages} from './terrain/terrain-stream.mjs';
import {createScenePhysics} from './physics/physics-site/scene.mjs';
import {projectScene} from './gpu/alpha/site/render/records.mjs';
const read=async p=>new Uint8Array(await readFile(new URL(p,import.meta.url)));
const json=async p=>JSON.parse(new TextDecoder().decode(await read(p)));
const sha=b=>createHash('sha256').update(b).digest('hex');
const snap=s=>JSON.stringify(s,(_,v)=>typeof v==='bigint'?String(v):v);
const need=(v,m)=>{if(!v)throw Error(m);};
async function reject(fn){try{await fn();return null;}catch(e){return String(e);}}
const report={scope:'actual A01/A03/A07 WASM + A02 Rust projection; Node only; no live GPU'};
const world='347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b';
const terrain='./terrain/';
const rt=await openWorldRuntime(await read(terrain+'strata_web.wasm'),{worldId:world,manifest:await read(terrain+'manifest.bin'),generator:await read(terrain+'generator.txt'),parameters:await read(terrain+'params.txt')});
const provider=await openTerrainPages(new URL(terrain,import.meta.url),world,'36185274197400813378bbf606a11481c72713a43e343abbf6b59f33bb1ab653',{fetcher:async u=>new Response(await readFile(fileURLToPath(u)))});
const stream=createChunkStream(rt,{expectedHash:provider.expectedHash,getTile:provider.getTile});
const phys=await json('./gpu/alpha/site/physics.json'),meta=await json('./gpu/alpha/site/render/scene.json'),gpuExpected=await json('./gpu/alpha/site/gpu-expected.json');
const base='./gpu/alpha/site/render/';
const records=await Promise.all(meta.records.map(async r=>({...r,bytes:await read(base+r.path)})));
const atlas={...meta.atlas,albedo:await read(base+meta.atlas.albedo),roughness:await read(base+meta.atlas.roughness)};
const spec={worldId:world,manifest:await read(base+meta.manifest),records,atlas};
const wasm=(await WebAssembly.instantiate(await read(base+'strata_a02.wasm'),{})).instance.exports;
const projection=await projectScene(wasm,spec);
for(const r of gpuExpected){let b=projection.chunks.find(x=>x.kind===r.kind&&x.sourceHash===r.sourceHash&&snap(x.origin.map(String))===snap(r.origin));need(b&&b.count===r.count&&sha(new Uint8Array(projection.verts.buffer,b.first*28,b.count*28))===r.sha256,'independent native stream mismatch');}
report.independentNativeProjectionBatches=gpuExpected.length;
function cat(rs,ts){return {worldId:world,planHashes:rs.filter(r=>r.kind===4).map(r=>r.sourceHash),tileHashes:Object.fromEntries(ts.map(t=>[t.chunk.join(','),t.sourceHash]))};}
const first={...phys,revision:1,plans:[{plan:phys.plan,colliders:phys.colliders}]};
const sim=await createScenePhysics(await read('./physics/physics-site/strata_a07_controller.wasm'));
sim.loadDistrict(first,cat(records,phys.tiles));const before=snap(sim.snapshot());
stream.update(BigInt(phys.spawn[0]),BigInt(phys.spawn[2]),3,6,1);need((await stream.settle()).ready,'A01 actual layer1 incomplete');const all=await provider.projectAdmitted(stream.tiles());
const selected=all.physicsTiles.filter(t=>phys.tiles.some(x=>x.chunk.join(',')===t.chunk.join(','))||t.chunk.join(',')==='2,18');need(selected.length===5,'5 actual tiles');
const ids=new Set(selected.map(t=>t.sourceHash)),nextRecords=[...records.filter(r=>r.kind===4),...all.renderRecords.filter(r=>ids.has(r.sourceHash))];
const next=await projectScene(wasm,{...spec,records:nextRecords});
const second={...first,revision:2,tiles:selected},c=cat(nextRecords,selected);
sim.prepareDistrict(second,c);sim.validateDistrict(2);need(snap(sim.snapshot())===before&&sim.streamStatus().revision===1,'prepare mutates active');sim.commitDistrict(2);need(snap(sim.snapshot())===before&&sim.streamStatus().revision===2,'commit changes pose/tick');
report.actualPhysicsTransition={admitted:all.physicsTiles.length,selected:selected.length,projectionBatches:next.chunks.length,revision:2,continuity:true,catalogEvidence:'source bytes and CPU Rust projection, not live GPU'};
const remote=selected.filter(t=>t.chunk[0]>=4),remoteIds=new Set(remote.map(t=>t.sourceHash)),rr=nextRecords.filter(r=>r.kind===4||remoteIds.has(r.sourceHash));
await projectScene(wasm,{...spec,records:rr});let err=await reject(()=>sim.prepareDistrict({...second,revision:3,tiles:remote},cat(rr,remote)));if(!err)err=await reject(()=>sim.validateDistrict(3));need(err,'missing support accepted');if(sim.streamStatus().preparedRevision===3)sim.abortDistrict(3);need(snap(sim.snapshot())===before&&sim.streamStatus().revision===2,'abort changes active state');report.rejectMissingSupport={error:err,oldStatePreserved:true};
stream.update(-100000n,100000n,2,6,0);need((await stream.settle()).ready,'A01 actual layer0 incomplete');const nature=await provider.projectAdmitted(stream.tiles()),center=nature.physicsTiles.find(t=>t.chunk.join(',')==='-10,10');need(center,'nature center');
const chunkIndex=await json('./city/chunk-index.json');need(nature.physicsTiles.every(t=>!chunkIndex[t.chunk.join(',')]),'natural test intersects planned lot');
const nc=cat(nature.renderRecords,nature.physicsTiles),ns=await createScenePhysics(await read('./physics/physics-site/strata_a07_controller.wasm'));
ns.loadDistrict({...first,revision:1,plans:[],tiles:nature.physicsTiles,origin:[-95000,center.heights[60],105000],spawn:[-95000,center.heights[60],105000]},nc);
report.nature={admitted:nature.physicsTiles.length,planCount:0,plannedBuildings:0,physicsRevision:ns.streamStatus().revision,grounded:ns.snapshot().grounded};
const emptyError=await reject(()=>projectScene(wasm,{...spec,records:nature.renderRecords,atlas:{...atlas,scope:'terrain-v1',sourceHashes:[]}}));
report.nature.a02ProjectionError=emptyError;report.nature.a02ProjectionAccepted=!emptyError;
report.provider=provider.stats();stream.dispose();rt.close();console.log(JSON.stringify(report,null,2));if(emptyError)process.exitCode=1;
