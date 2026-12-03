import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const {projectWestPaving:project}=await import(pathToFileURL(resolve(process.argv[2])));
const sha=x=>createHash('sha256').update(x).digest('hex');
const bytes=new TextEncoder().encode(JSON.stringify({positions:[['100','0','100'],['100','0','300'],['300','0','100']],faces:[[0,1,2,'road']]}));
const validation=p=>({...p,allowTiles:new Set(['0,0']),materials:{road:4}});
const spec={bytes,validate:validation,sha:sha(bytes),domain:'unit-fixture'};
const tile={key:'0,0',x:0,z:0,sourceHash:'1'.repeat(64)};
const input={west:-11,manifest:new Uint8Array(160),tiles:[tile]};
const ground={manifest:{worldId:'A'},verts:new Float32Array(4200),chunks:[{kind:10,count:600,first:0,origin:[0n,0n,0n],sourceHash:tile.sourceHash}]};
for(let i=0;i<600;i++){
 const [x,z]=[[0,0],[0,20],[20,0]][i%3];ground.verts.set([x,0,z,0,1,0,4],i*7);
}
const run=()=>project([spec],input,ground,null);
const cold=await run(),expected=cold[0].data.slice();
const warm=await run();assert.deepEqual(warm[0].data,expected);
cold[0].data.fill(999);assert.deepEqual((await run())[0].data,expected);
for(let i=0;i<600;i++)ground.verts[i*7+1]=.04;
await assert.rejects(run,/over 1cm/); // same source label AND same object, different actual terrain bytes
for(let i=0;i<600;i++)ground.verts[i*7+1]=0;
assert.deepEqual((await run())[0].data,expected); // failed probe did not replace good table
spec.bytes[4]^=1;await assert.rejects(run,/Exact authored road/);spec.bytes[4]^=1;
spec.validate=p=>({...validation(p),allowTiles:new Set()});await assert.rejects(run,/owner tile/);
spec.validate=p=>({...validation(p),positions:p.positions.map(([x,y,z])=>[x,'4',z])});
await assert.rejects(run,/over 1cm/); // altered validated sample XYZ cannot reuse an old delta
spec.validate=validation;input.west=-10;input.manifest[112]^=2;
for(let i=0;i<600;i++)ground.verts[i*7+1]=.04;
await assert.rejects(run,/over 1cm/);
for(let i=0;i<600;i++)ground.verts[i*7+1]=0;
assert.deepEqual((await run())[0].data,expected);
console.log('PASS warm bit parity, no mutable result handles, stale-labelled actual terrain, wrong XYZ, wrong bytes, changed validator, changed window+manifest, rollback after rejection');
