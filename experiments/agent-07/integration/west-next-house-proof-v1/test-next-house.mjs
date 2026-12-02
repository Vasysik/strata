import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {join} from 'node:path';

const [wasmPath,terrainPath,input]=process.argv.slice(2);
const wasm=await readFile(wasmPath), terrain=JSON.parse(await readFile(terrainPath));
const manifest=Buffer.from(terrain.manifest_b64,'base64');
const read=k=>readFile(join(input,k));
const tile=x=>Buffer.from(terrain.chunks.find(c=>c.chunk.join()===x).record_b64,'base64');
const host=tile('-10,5'),other=tile('-11,5');
const hex=b=>createHash('sha256').update(b).digest('hex');
const sizes={'43bd':[55,52],'69e4':[52,52]};
const {instance:{exports:e}}=await WebAssembly.instantiate(wasm);
const u32=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const pack=fields=>Buffer.concat([Buffer.from('NWH1'),...fields.flatMap(b=>[u32(b.length),b])]);
function check(packet){
 const p=e.a07_west_next_house_reserve(packet.length);assert(p>0);
 new Uint8Array(e.memory.buffer,p,packet.length).set(packet);
 const code=e.a07_west_next_house_verify();
 const out=Buffer.from(new Uint8Array(e.memory.buffer,e.a07_west_next_house_result_ptr(),e.a07_west_next_house_result_len()));
 return {code,out,r:JSON.parse(out)};
}
function parity(a,b){
 if(typeof a==='number'||typeof b==='number'){assert(typeof a==='number'&&typeof b==='number'&&Math.abs(a-b)<=1e-8);return;}
 if(a!==null&&b!==null&&typeof a==='object'&&typeof b==='object'){
  assert.deepEqual(Object.keys(a),Object.keys(b));for(const k of Object.keys(a))parity(a[k],b[k]);return;
 }
 assert.deepEqual(a,b);
}
const receipts=[];
for(const [k,ks] of Object.entries(sizes)){
 const wrong=k==='43bd'?'69e4':'43bd';
 const v=[manifest,host,await read(k+'-base.json'),await read(k+'-house.json')], valid=pack(v);
 const negatives=[];
 for(let i=0;i<4;i++){const f=v.map(x=>Buffer.from(x));f[i][77]^=1;negatives.push(pack(f));}
 negatives.push(pack([manifest,other,v[2],v[3]]),pack([manifest,host,await read(wrong+'-base.json'),v[3]]),
  pack([manifest,host,v[2],await read(wrong+'-house.json')]),Buffer.concat([valid,Buffer.from([0])]),valid.subarray(0,valid.length-1));
 for(const bad of negatives){const c=check(bad);assert.equal(c.code,1);assert.equal(c.r.status,'REJECTED');}
 const {code,r,out}=check(valid);assert.equal(code,0);assert.equal(r.status,'PASS');
 assert.deepEqual(check(valid).out,out);
 const native=await read(k+'-native.json');parity(r,JSON.parse(native));
 const routes=r.open_routes.map(({target,run},i)=>{
  assert.equal(run.status,'PASS');assert.equal(run.reached.length,ks[i]);assert.equal(run.recoveries,0);
  assert.equal(run.reached[0].material,1);assert.equal(run.reached.at(-1).material,2);
  assert(run.reached.some(p=>p.role==='front-door')&&run.reached.some(p=>p.role==='upper-common-landing'));
  return {target,witnesses:run.reached.length,ticks:run.ticks,metres:run.length_m};
 });
 assert.equal(r.fixed_controls.length,4);
 const controls=r.fixed_controls.map(c=>{
  assert(c.physical_denial&&c.paired_open_prefix&&c.stopped_on_correct_storey);assert.equal(c.receipt.stationary_ticks,30);
  return {target:c.target,closed:c.only_closed_leaf,contact_m:c.closed_leaf_contact_m,tick:c.receipt.tick};
 });
 receipts.push({parcel:r.parcel,sha256_base:hex(v[2]),sha256_house:hex(v[3]),sha256_native_with_lf:hex(native),
  sha256_wasm_result_no_lf:hex(out),invalid_packets_rejected:negatives.length,wasm_replay_byte_identical:true,
  source_prisms:r.structure_and_door_prisms,retained:r.original_retained,removed:r.explicitly_removed_internal_decks,routes,controls});
}
console.log(JSON.stringify({status:'PASS',wasm_local_build_sha256:hex(wasm),houses:receipts},null,2));
