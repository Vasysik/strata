// Packaging only: no generators, renderer, physics, canonical codec or mock runtime.
import {readFile,writeFile,mkdir,copyFile,realpath,lstat} from 'node:fs/promises';
import {resolve,dirname,join,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {s1} from './s1-state.mjs';
const here=dirname(fileURLToPath(import.meta.url)),repo=resolve(here,'../..');
const [sourceArg,outputArg]=process.argv.slice(2);
if(!sourceArg||!outputArg)throw Error('Usage: node stage-s1.mjs PRODUCER_BUNDLE NEW_OUTPUT_DIRECTORY');
const source=await realpath(sourceArg),out=resolve(outputArg);
if(out===source||out.startsWith(source+sep)||source.startsWith(out+sep))throw Error('Bundle and output must be separate');
const digest=b=>createHash('sha256').update(b).digest('hex');
const isHash=s=>typeof s==='string'&&/^[0-9a-f]{64}$/.test(s);
const allowed=p=>typeof p==='string'&&p.length<=160&&p.split('/').every(x=>/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(x)&&x!=='.'&&x!=='..');
async function bytes(path,limit){
 if(!allowed(path))throw Error('Unsafe producer path: '+path);
 const p=join(source,path),st=await lstat(p),actual=await realpath(p);
 if(!st.isFile()||st.size>limit||actual!==p||!actual.startsWith(source+sep))throw Error('Invalid producer asset: '+path);
 return readFile(p);
}
const receipt=JSON.parse((await bytes('bundle.json',1000000)).toString('utf8'));
if(receipt.stage!=='s1-offline-candidate'||!receipt.producers||!receipt.files||typeof receipt.files!=='object')throw Error('Expected producer bundle receipt');
for(const agent of ['A01','A02','A03','A04','A05','A06','A07'])if(!/^[a-f0-9]{40}$/.test(receipt.producers[agent]||''))throw Error('Missing producer SHA '+agent);
for(const p of ['scene.json','history.json','manifest.bin','generator.txt','params.txt','runtime.mjs'])if(!Object.hasOwn(receipt.files,p))throw Error('Missing S1 producer output '+p);
const files=Object.entries(receipt.files);
if(files.length>256||!['render/strata_a02.wasm','physics/strata_a07_controller.wasm','render/camera.mjs','physics.json','acoustics.json','s1-route-tracker.mjs'].every(p=>Object.hasOwn(receipt.files,p)))throw Error('Missing actual WASM payload or excess assets');
const reserved=new Set(['index.html','build.json','bundle.json','s1-app.mjs','s1-state.mjs','s1-input.mjs','audio.mjs','legacy']);
let total=0;const loaded=new Map();
for(const [p,hash] of files){
 if(!isHash(hash)||!allowed(p)||reserved.has(p.split('/')[0]))throw Error('Invalid/reserved producer asset '+p);
 const b=await bytes(p,64*1024*1024);total+=b.length;if(total>128*1024*1024)throw Error('Producer bundle too large');
 if(digest(b)!==hash)throw Error('Producer asset digest mismatch: '+p);loaded.set(p,b);
}
for(const p of ['render/strata_a02.wasm','physics/strata_a07_controller.wasm'])if(loaded.get(p).subarray(0,4).toString('hex')!=='0061736d')throw Error('Invalid WASM '+p);
const manifest=loaded.get('manifest.bin');
if(manifest.length!==160||manifest.subarray(0,8).toString('ascii')!=='STRATAC1')throw Error('C1 manifest length/magic mismatch');
// Check byte commitments; A01 runtime must independently decode and validate the actual manifest and world.
if(digest(loaded.get('generator.txt'))!==manifest.subarray(64,96).toString('hex')||digest(loaded.get('params.txt'))!==manifest.subarray(96,128).toString('hex'))throw Error('C1 generator/parameter commitment mismatch');
const scene=JSON.parse(loaded.get('scene.json').toString('utf8')),graph=JSON.parse(loaded.get('history.json').toString('utf8'));
const bound=s1.bind(scene,graph);
if(receipt.world!==bound.world)throw Error('Receipt WorldId mismatch');
const sha=execFileSync('git',['-C',repo,'rev-parse','HEAD'],{encoding:'utf8'}).trim();
// No output on failed validation; directory must be new.
await mkdir(out);
for(const [p,b] of loaded){await mkdir(dirname(join(out,p)),{recursive:true});await writeFile(join(out,p),b);}
for(const [src,dest] of [['s1.html','index.html'],['s1-app.mjs','s1-app.mjs'],['s1-state.mjs','s1-state.mjs'],['s1-input.mjs','s1-input.mjs'],['audio.mjs','audio.mjs']])await copyFile(join(here,src),join(out,dest));
await mkdir(join(out,'legacy'));await mkdir(join(out,'legacy/core'));
for(const p of ['index.html','game.js','standalone.html'])await copyFile(join(repo,'prototype',p),join(out,'legacy',p));
let legacyWasm=false;
for(const p of ['prototype/core/strata_core.wasm','prototype/core/target/wasm32-unknown-unknown/release/strata_core.wasm']){try{await copyFile(join(repo,p),join(out,'legacy/core/strata_core.wasm'));legacyWasm=true;break;}catch(e){if(e.code!=='ENOENT')throw e;}}
await writeFile(join(out,'bundle.json'),JSON.stringify(receipt,null,2));
await writeFile(join(out,'build.json'),JSON.stringify({stage:'s1-offline-candidate',commit:sha,world_id:bound.world,plan_hash:bound.planHash,producers:receipt.producers,network:'offline',legacyWasm,acceptance:'pending-browser-CI',assets:receipt.files},null,2));
console.log('S1 candidate staged; requires real browser acceptance:',out);
