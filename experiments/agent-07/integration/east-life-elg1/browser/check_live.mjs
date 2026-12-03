import fs from 'node:fs';import path from 'node:path';import assert from 'node:assert/strict';
const [base,receipt]=process.argv.slice(2);
const {instance}=await WebAssembly.instantiate(fs.readFileSync(path.join(base,'live.wasm')),{}),a=instance.exports,ref=JSON.parse(fs.readFileSync(receipt));
let count=0;function enter(u){const p=a.elg_live_reserve(u.length);assert(p>0);new Uint8Array(a.memory.buffer,p,u.length).set(u);return a.elg_live_enter();}
const tests={};
for(const name of ['continue','freeze-annex','retire']){
 const raw=fs.readFileSync(path.join(base,name+'.elp')),r=ref.receipts[name];assert.equal(enter(raw),0);
 for(let i=0;i<r.last_tick;i++)assert.equal(a.elg_live_tick(-.57,0,0,8),0);
 for(let i=0;i<3;i++)assert(Math.abs(a.elg_live_read(i)-r.final_feet[i])<1e-8);
 assert.equal(a.elg_live_read(7),0);assert.equal(a.elg_live_read(6),r.last_tick);let offsets=[0],idx=4;
 for(let i=0;i<4;i++){const n=raw.readUInt32LE(idx);offsets.push(idx+4+Math.floor(n/2));idx+=n+4;}
 const variants=offsets.map(n=>{const b=Buffer.from(raw);b[n]^=1;return b;});variants.push(raw.subarray(0,-1),Buffer.concat([raw,Buffer.from([1])]));
 for(const v of variants){assert.notEqual(enter(v),0);assert(Number.isNaN(a.elg_live_read(0)));assert.notEqual(a.elg_live_tick(1,0,0,8),0);count++;}
 assert.equal(enter(raw),0);assert.notEqual(a.elg_live_tick(1,1,0,8),0);assert.equal(a.elg_live_read(6),0);assert.notEqual(a.elg_live_tick(NaN,0,0,0),0);
 tests[name]={unchangedReferenceTick:r.last_tick,unchangedPose:r.final_feet,invalidPacketCases:variants.length};}
console.log(JSON.stringify({referenceParity:tests,totalRejections:count},null,2));
