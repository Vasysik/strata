// A00 independent use of actual A01/A03/A02/A07/A06 modules; no geometry generator.
// node candidate-dev-runtime.mjs STAGE
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const [stage]=process.argv.slice(2);
const url=p=>pathToFileURL(resolve(stage,p));
const read=async p=>new Uint8Array(await readFile(url(p)));
const json=async p=>JSON.parse(new TextDecoder().decode(await read(p)));
const sha=b=>createHash('sha256').update(b).digest('hex');
const need=(v,m)=>{if(!v)throw Error(m);};
async function rejects(fn){try{await fn();return false;}catch{return true;}}
const fetcher=async u=>new Response(await readFile(fileURLToPath(u)));
const r=await json('intake-receipt.json'),context=await read('context.bin'),manifest=await read('terrain/manifest.bin');
const sourceWorld=r.source_world,contextId=r.context_id;
need(sha(context)===r.context_sha256&&sha(await read('dev-manifest.bin'))===r.dev_manifest_sha256&&sha(await read('city/city.json'))===r.city_sha256&&sha(await read('grammar.txt'))===r.grammar_sha256,'intake context commitment');
const {openDevelopmentArchitecture}=await import(url('codec-x86/development.mjs'));
const {openWorldRuntime,createChunkStream}=await import(url('codec-x86/world-stream.mjs'));
const {openTerrainPages}=await import(url('terrain/terrain-stream.mjs'));
const {openDevelopmentCityMaterials}=await import(url('materials/city/district-materials.mjs'));
const {createScenePhysics}=await import(url('physics/physics-site/scene.mjs'));
const {projectScene}=await import(url('gpu/alpha/site/render/records.mjs'));
const golden=Object.fromEntries(new TextDecoder().decode(await read('codec-x86/development-native.txt')).trim().split('\n').map(l=>l.split('=')));
const hex=x=>Uint8Array.from(Buffer.from(x,'hex'));
const c1=await read('game/render/data/building.c1');
const c1hash='5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1';
const report={scope:'exact actual city records in A01 Node WASM; no fresh GPU acceptance',contexts:[],actualRecords:0};
for(const arch of ['codec-x86','codec-arm']){
 const wasm=await read(arch+'/strata_web.wasm');
 const d=await openDevelopmentArchitecture(wasm,{context,contextId});
 const g=await openDevelopmentArchitecture(wasm,{context:hex(golden.context),contextId:golden.context_id});
 need(g.verifyPlan(golden.source_hash,hex(golden.plan))&&g.verifyMesh(golden.mesh_hash,hex(golden.plan),hex(golden.mesh))&&g.verifyCollider(golden.collider_hash,hex(golden.plan),hex(golden.collider)),'golden records');
 need(await rejects(()=>openDevelopmentArchitecture(wasm,{context,contextId:sourceWorld})),'source world accepted as DEV context');
 need(await rejects(()=>d.verifyPlan(c1hash,c1))&&await rejects(()=>d.verifyPlan(golden.source_hash,hex(golden.plan))), 'C1 or other-context plan admitted');
 // Use the existing A05 TSV/pack format, no parallel city DTO or codec.
 const rows=async path=>{const [header,...lines]=new TextDecoder().decode(await read(path)).trimEnd().split('\n'),keys=header.split('\t');return lines.map(l=>Object.fromEntries(l.split('\t').map((v,i)=>[keys[i],v])));};
 let plans=0,meshes=0,colliders=0;
 for(const row of await rows('arch/buildings.tsv')){
  const p='arch/buildings/'+row.parcel+'/',plan=await read(p+'plan.dev');d.verifyPlan(row.source_hash,plan);plans++;
  for(const m of await rows(p+'meshes.tsv')){d.verifyMesh(m.hash,plan,await read(p+m.record));meshes++;}
  const packed=await read(p+'colliders.pack');let off=0;
  for(const c of await rows(p+'colliders.tsv')){const end=off+Number(c.bytes);d.verifyCollider(c.hash,plan,packed.subarray(off,end));off=end;colliders++;}
  need(off===packed.length,'collider pack length');
  if(plans%10===0)console.error(arch,plans,'plans',colliders,'colliders');
 }
 need(plans===r.geometry.plans&&meshes===r.geometry.meshes&&colliders===r.geometry.colliders,'record count closure');
 report.contexts.push({arch,contextOpened:true,goldenPlanMeshCollider:true,rejectC1AndWrongContext:true,verifiedPlans:plans,verifiedMeshes:meshes,verifiedColliders:colliders});
 report.actualRecords=plans+meshes+colliders;g.close();d.close();
}
const world=await openWorldRuntime(await read('codec-x86/strata_web.wasm'),{worldId:sourceWorld,manifest,generator:await read('terrain/generator.txt'),parameters:await read('terrain/params.txt')});
need(await rejects(async()=>openWorldRuntime(await read('codec-x86/strata_web.wasm'),{worldId:contextId,manifest,generator:await read('terrain/generator.txt'),parameters:await read('terrain/params.txt')})),'DEV ID admitted as C1 source');
const provider=await openTerrainPages(new URL('terrain/',pathToFileURL(resolve(stage)+'/')),sourceWorld,'36185274197400813378bbf606a11481c72713a43e343abbf6b59f33bb1ab653',{fetcher});
const stream=createChunkStream(world,{expectedHash:provider.expectedHash,getTile:provider.getTile});
stream.update(-100000n,100000n,2,6,0);need((await stream.settle()).ready,'natural stream incomplete');
const nature=await provider.projectAdmitted(stream.tiles());
const city=await json('city/city.json');const lots=city.frames.at(-1).towns.flatMap(t=>t.lots);
need(nature.physicsTiles.every(t=>lots.every(l=>{const [x0,z0,x1,z1]=l.footprint_cm;const [x,z]=t.chunk;return x1<=x*10000||x0>=(x+1)*10000||z1<=z*10000||z0>=(z+1)*10000;})),'natural window overlaps lot');
need(nature.physicsTiles.every(t=>t.worldId===sourceWorld&&t.layer===0),'terrain source identity changed');
const c={worldId:sourceWorld,planHashes:[],tileHashes:Object.fromEntries(nature.physicsTiles.map(t=>[t.chunk.join(','),t.sourceHash]))};
const phys=await json('game/physics.json'),center=nature.physicsTiles.find(t=>t.chunk.join(',')==='-10,10');
const sim=await createScenePhysics(await read('physics/physics-site/strata_a07_controller.wasm'));
sim.loadDistrict({...phys,revision:1,plans:[],tiles:nature.physicsTiles,origin:[-95000,center.heights[60],105000],spawn:[-95000,center.heights[60],105000]},c);
need(sim.snapshot().grounded,'natural scene ungrounded');
const meta=await json('game/render/scene.json'),atlas={...meta.atlas,albedo:await read('game/render/'+meta.atlas.albedo),roughness:await read('game/render/'+meta.atlas.roughness)};
const wasm=(await WebAssembly.instantiate(await read('game/render/strata_a02.wasm'),{})).instance.exports;
let projectionError=null;try{await projectScene(wasm,{worldId:sourceWorld,manifest,records:nature.renderRecords,atlas:{...atlas,scope:'terrain-v1',sourceHashes:[]}});}catch(e){projectionError=String(e);}
need(projectionError,'empty render blocker changed; perform live GPU test');
const materialOptions={sourceWorld,indexSha256:'bae5abf629ccb6a044b830af0077f3f862de1cd416c40f161d5d8c8bb0dffc62',fetcher};
const materialURL=url('materials/city/city-materials.json');
const old=await openDevelopmentCityMaterials(materialURL,{...materialOptions,sourceCitySha256:r.material_city_sha256});
need(await rejects(()=>openDevelopmentCityMaterials(materialURL,{...materialOptions,sourceCitySha256:r.city_sha256})),'stale materials accepted for revised city');
report.nature={tiles:nature.physicsTiles.length,plans:0,grounded:true,a02ProjectionError:projectionError,sourceWorld,devContextRejectedAsTerrainWorld:true};report.materials={oldCatalogOpened:true,revisedCityRejected:true};
stream.dispose();world.close();console.log(JSON.stringify(report,null,2));process.exitCode=1; // not a playable candidate
