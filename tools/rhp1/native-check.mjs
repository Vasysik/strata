import assert from 'node:assert/strict';import fs from 'node:fs/promises';import {createHash} from 'node:crypto';
import {openRegionalHistory,RHP1_WASM} from './regional-history.mjs';
const [base,stage,proof]=process.argv.slice(2),read=(p)=>fs.readFile(p),sha=b=>createHash('sha256').update(b).digest('hex');
const good=await read(stage+'/rhp1.wasm'),nature=await read(stage+'/nature_wasm.wasm');assert.equal(sha(good),RHP1_WASM);
const broken=Uint8Array.from(good);broken[broken.length-1]^=1;await assert.rejects(openRegionalHistory(broken,nature),/digest/);
const api=await openRegionalHistory(good,nature);const checks={};
for(const [x,z] of [[-1,0],[-2,0],[-2,1],[3,4],[4,4],[-2500,2499],[2499,-2500]]){
 const k=[x,z],p=await api.request(x,z,{reverse:false}),forward=await read(base+'/'+k+'/metro.tsv');
 const r=await api.request(x,z,{reverse:true});assert.deepEqual(p,r);assert.equal(p.source.regionLedgerSha256,sha(forward));
 assert.equal(p.source.natureSha256,sha(await read(base+'/'+k+'/nature.bin')));checks[k]={ledger:sha(forward),parcels:p.briefs.length,streets:p.streets.length};
}
assert.equal(checks['-1,0'].ledger,'5b6b970241b4eb082e6ca44c848d4464acda678a003d485c9af26d6ee8ad39f4');assert.equal(checks['-2,1'].parcels,212);assert.equal(checks['-2,0'].parcels,0);
await fs.writeFile(proof,JSON.stringify(checks,null,2)+'\n');
