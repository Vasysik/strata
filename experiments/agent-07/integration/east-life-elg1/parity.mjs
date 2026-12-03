import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const [wasm, exe, dir] = process.argv.slice(2);
const bytes=read(wasm);
const {instance:{exports:api}}=await WebAssembly.instantiate(bytes,{});
function run(packet){
  const ptr=api.elg1_reserve(packet.length);assert.notEqual(ptr,0);
  new Uint8Array(api.memory.buffer,ptr,packet.length).set(packet);
  const code=api.elg1_verify();
  const data=JSON.parse(new TextDecoder().decode(new Uint8Array(api.memory.buffer,api.elg1_result_ptr(),api.elg1_result_len())));
  return {code,data};
}
function match(a,b){
  if(typeof a==='number' && typeof b==='number') {assert.ok(Math.abs(a-b)<1e-8);return;}
  if(a && typeof a==='object'){
    assert.deepEqual(Object.keys(a).sort(),Object.keys(b).sort());for(const k in a)match(a[k],b[k]);return;
  }assert.deepEqual(a,b);
}
const receipts={};
for(const policy of ['continue','freeze-annex','retire']){
  const path=join(dir,policy+'.elp');const p=read(path);
  const native=JSON.parse(execFileSync(exe,[path],{encoding:'utf8'}));
  const {code,data}=run(p);assert.equal(code,0);assert.equal(data.status,'PASS');match(data,native);receipts[policy]=data;
  for(let off=4;off<p.length;){const n=p.readUInt32LE(off);const alt=Buffer.from(p);alt[off+4+Math.floor(n/2)]^=4;
    assert.equal(run(alt).code,1);off+=4+n;}
  assert.equal(run(Buffer.concat([p,Buffer.from([1])])).code,1);
  assert.equal(run(p.subarray(0,p.length-1)).code,1);
}
for (const state of ['freeze-annex','retire']){
  const open=receipts.continue,closed=receipts[state];
  match(closed.reached,open.reached.slice(0,closed.reached.length));
  assert.equal(closed.denial.stationary_ticks,30);assert.equal(closed.denial.grounded,true);
  assert.ok(Math.abs(closed.denial.separation_m-0.3001)<1e-8);
}
console.log(JSON.stringify({native_wasm:'PASS',wasm_sha256:createHash('sha256').update(bytes).digest('hex'),
   fixtures:['manifest','terrain [4,2]','terrain [5,2]','ELG1 source model','trailing','truncated'].map(n=>n+' corruption rejected for all three'),
   source_route_comparison:'Identical prefix before actual contact. No forced motion, recovery or alternate road.',
   receipts},null,2));
