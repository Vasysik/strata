// Execute the exact A01 WASM codec and A06 acoustic consumer on ALL actual plans.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {resolve,join} from 'node:path';
import {createHash} from 'node:crypto';
const root=resolve(process.argv[2]),before=resolve(process.argv[3]);
const raw=async name=>new Uint8Array(await readFile(join(root,name)));
const doc=async name=>JSON.parse(await readFile(join(root,name),'utf8'));
const sha=b=>createHash('sha256').update(b).digest('hex');
const scene=await doc('scene.json'),catalog=await doc('city-catalog.json'),audio=await doc('materials/city-acoustics.json');
const {openDevelopmentArchitecture}=await import(pathToFileURL(join(root,'render/development.mjs')));
const {createCityAcoustics}=await import(pathToFileURL(join(root,'materials/city-acoustics.mjs')));
const codec=await openDevelopmentArchitecture(await raw('terrain/strata_web.wasm'),{context:await raw('context.bin'),contextId:scene.contextId});
const api=createCityAcoustics(audio,scene,catalog.plans);
assert.equal(api.roomCount,1747);
let plans=0,rooms=0,meshes=0,colliders=0;
const binding=await doc('materials/plan-bindings.json'),index=await doc('materials/city-materials.json');
const byParcel=new Map(index.profiles.map(p=>[p.parcel,p]));
for(const p of Object.values(catalog.plans)){
 const folder='city-buildings/'+p.parcel+'/',plan=await raw(folder+'plan.dev');
 codec.verifyPlan(p.sourceHash,plan);
 assert.equal(sha(plan),sha(await readFile(join(before,folder,'plan.dev'))));
 const page=byParcel.get(p.parcel),b=binding.bindings[p.sourceHash],base='materials/lots/'+p.parcel+'/';
 assert.equal(b.albedoSha256,page.albedo_sha256);
 assert.equal(b.roughnessSha256,page.roughness_sha256);
 assert.equal(sha(await raw(base+'albedo.rgba')),b.albedoSha256);
 assert.equal(sha(await raw(base+'roughness.r8')),b.roughnessSha256);
 for(const m of p.meshes){const bytes=await raw(folder+m.file);codec.verifyMesh(m.hash,plan,bytes);assert.equal(sha(bytes),sha(await readFile(join(before,folder,m.file))));meshes++;}
 const pack=await raw(folder+'colliders.pack');
 for(const c of p.colliders){codec.verifyCollider(c.hash,plan,pack.slice(c.offset,c.offset+c.length));colliders++;}
 for(const r of p.rooms){
  const pos=r.min.map((x,i)=>Math.floor((x+r.max[i])/2)+p.origin[i]);
  const a=api.sample({planHash:p.sourceHash,room:r.id,parcel:p.parcel},1,pos,true,[p.parcel]);
  assert.equal(a.room,r.id);assert.equal(a.stepHz,350);assert.ok(a.rt60Ms>=150&&a.rt60Ms<=3000);assert.ok(a.wind>=0&&a.wind<=1);
  rooms++;
 }
 const steel=api.sample(null,4,p.origin,true,[p.parcel]);assert.equal(steel.stepHz,1800);assert.equal(steel.rt60Ms,0);
 assert.equal(api.sample(null,1,p.origin,false,[p.parcel]).stepHz,null);
 plans++;
}
assert.equal(plans,63);assert.equal(rooms,1747);assert.equal(meshes,126);assert.equal(colliders,19931);
assert.throws(()=>createCityAcoustics({...audio,contextId:'0'.repeat(64)},scene,catalog.plans),/context/);
const bad=structuredClone(audio);bad.plans[Object.keys(bad.plans)[0]].rooms[0].bounds_cm[0]++;
assert.throws(()=>createCityAcoustics(bad,scene,catalog.plans),/room bounds/);
assert.throws(()=>api.sample({planHash:'0'.repeat(64),room:'0'.repeat(64)},1,[0,0,0],true,[]),/room/);
codec.close();
console.log(JSON.stringify({plans,meshes,colliders,rooms,negativeControls:3,scope:'actual WASM admission and acoustic sampling; not measured audio'},null,2));
