// Diagnostic-only test against exact A09 artifact; no S1 genesis or mock IDB.
import {readFile,mkdir,mkdtemp,copyFile,rm} from 'node:fs/promises';
import {resolve,dirname,join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {tmpdir} from 'node:os';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const site=resolve(process.argv[2]??'');
const work=await mkdtemp(join(tmpdir(),'a10-note-'));
try{
 await mkdir(join(work,'storage'));
 for(const [name,hash] of Object.entries({'outbox.mjs':'521c1e60d6f95c7c3bab4a59bc291e5d2527170fb05f65d2dba8b5df5385162d','strata_a09_signed_log.wasm':'3d9a6540f0800a42fa3b2215d875f7d570eb281ad9995a14a89d30199fb9ee84'})){
  const bytes=await readFile(join(site,name));assert.equal(createHash('sha256').update(bytes).digest('hex'),hash);await copyFile(join(site,name),join(work,'storage',name));
 }
 await copyFile(join(dirname(fileURLToPath(import.meta.url)),'s1-notebook.mjs'),join(work,'s1-notebook.mjs'));
 const {EventCodec}=await import(pathToFileURL(join(work,'storage/outbox.mjs')));
 const {displayVerifiedNote,openNotebook}=await import(pathToFileURL(join(work,'s1-notebook.mjs')));
 const manifest=new Uint8Array(await readFile(join(site,'manifest.bin')));
 assert.notEqual(new TextDecoder().decode(manifest.subarray(16,32)),'STRATA-S1-DEV001');
 const {instance}=await WebAssembly.instantiate(await readFile(join(work,'storage/strata_a09_signed_log.wasm')),{});
 const codec=new EventCodec(instance,manifest,[-1n,0n]),seed=crypto.getRandomValues(new Uint8Array(32));
 const hex=b=>Buffer.from(b).toString('hex');let prev=new Uint8Array(32),frames=[];
 for(let i=1;i<=3;i++){
  const frame=codec.create(seed,BigInt(i),prev,1,[-123n,0n,12n],'A10 signed diagnostic <img> '+i),m=codec.verify(frame);
  const entry={id:hex(m.id),frame,state:'pending',replicated:0},note=displayVerifiedNote(codec,entry);
  assert.deepEqual(note.feet,[-123,0,12]);assert.equal(note.text,'A10 signed diagnostic <img> '+i);assert.equal(note.counter,String(i));assert.equal(note.prev,hex(prev));assert.equal(note.frameHex,hex(frame));assert.equal(note.replicated,0);
  prev=m.id;frames.push(entry);
 }
 const last=frames.at(-1),bad=last.frame.slice();bad[bad.length-1]^=1;
 assert.throws(()=>displayVerifiedNote(codec,{...last,frame:bad}));assert.throws(()=>displayVerifiedNote(codec,{...last,replicated:1}));assert.throws(()=>displayVerifiedNote(codec,{...last,id:'0'.repeat(64)}));await assert.rejects(openNotebook(manifest,'',{},''),/Official external/);
 console.log('PASS actual A09 WASM 3 signed notes and 4 rejection cases; no IDB in Node');
}finally{await rm(work,{recursive:true,force:true});}
