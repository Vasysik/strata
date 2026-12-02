import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
import {openDevelopmentCityMaterials,openDistrictMaterials} from './district-materials.mjs';

const url=pathToFileURL(resolve(process.argv[2],'city-materials.json'));
const bytes=await readFile(url);
const index=JSON.parse(bytes);
const sha=b=>createHash('sha256').update(b).digest('hex');
const options={sourceWorld:index.source_world,sourceCitySha256:index.source_city_sha256,indexSha256:sha(bytes),maxPages:8,
 fetcher:async u=>new Response(await readFile(u))};
const loader=await openDevelopmentCityMaterials(url,options);
assert.equal(loader.canonicalWorld,false);
assert.equal(loader.profileIds().length,index.profiles.length);
assert.equal(index.profiles.length,63);
const request=p=>({sourceCitySha256:index.source_city_sha256,parcel:p.parcel,building:p.building,history:p.history});
const pages=await Promise.all(index.profiles.slice(0,8).map(p=>loader.acquireForDevelopmentBuilding(request(p))));
await assert.rejects(loader.acquireForDevelopmentBuilding(request(index.profiles[8])),/budget exhausted/);
assert.equal(loader.stats().reservedBytes,8*416160);
for(const p of pages)p.release();
for(const p of index.profiles){
 const page=await loader.acquireForDevelopmentBuilding(request(p));
 assert.equal(sha(page.albedo),p.albedo_sha256);
 assert.equal(sha(page.roughness),p.roughness_sha256);
 page.release();
 assert.ok(loader.stats().pages<=8);
}
await assert.rejects(loader.acquireForDevelopmentBuilding({...request(index.profiles[0]),building:'0'.repeat(64)}),/provenance/);
await assert.rejects(loader.acquireForDevelopmentBuilding({...request(index.profiles[0]),history:'0'.repeat(64)}),/history/);
await assert.rejects(loader.acquireForPlan({}),/canonical plan/);
await assert.rejects(openDistrictMaterials(url,{...options,worldId:index.source_world}),/identity mismatch/);
await assert.rejects(openDevelopmentCityMaterials(url,{...options,sourceCitySha256:'0'.repeat(64)}),/identity mismatch/);
const corrupt=await openDevelopmentCityMaterials(url,{...options,fetcher:async u=>{
 const data=await readFile(u);if(String(u).endsWith('albedo.rgba'))data[0]^=1;return new Response(data);
}});
await assert.rejects(corrupt.acquireForDevelopmentBuilding(request(index.profiles[0])),/digest mismatch/);
assert.equal(corrupt.stats().pages,0);
console.log(JSON.stringify({actualPages:index.profiles.length,negativeControls:7,cache:loader.stats(),canonicalBindingRejected:true},null,2));
