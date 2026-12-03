// Packaging only: no generators, renderer, physics, canonical codec or mock runtime.
import {readFile,writeFile,mkdir,copyFile,realpath,lstat} from 'node:fs/promises';
import {resolve,dirname,join,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {s1} from './s1-state.mjs';
const here=dirname(fileURLToPath(import.meta.url)),repo=resolve(here,'../..');
const [sourceArg,outputArg,legacyArg,a09Arg]=process.argv.slice(2);
if(!sourceArg||!outputArg||!legacyArg||!a09Arg)throw Error('Usage: node stage-s1.mjs PRODUCER_BUNDLE NEW_OUTPUT_DIRECTORY VERIFIED_LEGACY_SITE VERIFIED_A09_SITE');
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
for(const p of ['scene.json','history.json','manifest.bin','generator.txt','params.txt','runtime.mjs','genesis.json','gpu-expected.json','s1-gpu-audit.mjs'])if(!Object.hasOwn(receipt.files,p))throw Error('Missing S1 producer output '+p);
const files=Object.entries(receipt.files);
if(files.length>256||!['render/strata_a02.wasm','physics/strata_a07_controller.wasm','render/camera.mjs','physics.json','acoustics.json','s1-route-tracker.mjs'].every(p=>Object.hasOwn(receipt.files,p)))throw Error('Missing actual WASM payload or excess assets');
const reserved=new Set(['index.html','build.json','bundle.json','s1-app.mjs','s1-state.mjs','s1-input.mjs','audio.mjs','legacy','storage','s1-notebook.mjs','district-exploration.mjs']);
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
const physics=JSON.parse(loaded.get('physics.json').toString('utf8'));
const render=JSON.parse(loaded.get('render/scene.json').toString('utf8'));
const catalog=receipt.sourceCatalog;
const hashSet=(a,b)=>a.length===b.length&&new Set(a).size===a.length&&new Set(b).size===b.length&&a.every(h=>b.includes(h));
if(!catalog||physics.worldId!==bound.world||physics.plan.sourceHash!==bound.planHash||render.worldId!==bound.world||!Array.isArray(physics.tiles)||!Array.isArray(render.records))throw Error('Missing producer catalog');
const tileMap=Object.fromEntries(physics.tiles.map(t=>[t.chunk.join(','),t.sourceHash]));
const keys=Object.keys(tileMap);
if(keys.length!==physics.tiles.length||keys.length!==Object.keys(catalog).length||keys.some(k=>catalog[k]!==tileMap[k])||!hashSet(Object.values(tileMap),scene.physics.terrainHashes))throw Error('Physics source catalog mismatch');
const planRecords=render.records.filter(t=>t.kind===4),tileRecords=render.records.filter(t=>t.kind===10);
if(planRecords.length!==1||planRecords[0].sourceHash!==bound.planHash||render.records.length!==tileRecords.length+1||!hashSet(tileRecords.map(t=>t.sourceHash),Object.values(tileMap)))throw Error('Renderer source catalog mismatch');
const sha=execFileSync('git',['-C',repo,'rev-parse','HEAD'],{encoding:'utf8'}).trim();
const legacy=await realpath(legacyArg);
const legacyHashes={
 'audio.mjs':'807d2d1703adf56525c830fdd03617b439690b1ce1827b9603887e98ae283b7e',
 'build.json':'10cd102301aea3b5f5e358bdaa580e557c837ce879526e02051d8bf49029c7d8',
 'core/strata_core.wasm':'bd63f37d530f5155cc6a3879de5815a1ea7704cb34c7213fa08d3cdd04fdf2e3',
 'game.js':'c2fe32257f519cfc9a0c1c540e2e8fed64a2b98327b17af08728db379844fdbc',
 'history.json':'5bdb3cddfa58d26324cb30a40aba34e3b65fdc4a3611c7aaee2aa978cec17cd0',
 'index.html':'0f31bdf72d97e5ec2d4f7163e227e5836b2eac86c73aef9bf8a0e5bfae22a5aa',
 'preview-state.mjs':'7f92950953e77df1d932e04d92ab0e8acc62cd6d9a45989c09dd936c97b4bfe5',
 'preview.mjs':'d3d6be9d583f0e7704255292462b6a31130761650586642a7d2e7ed59d52064d'
};
const legacyBytes=new Map();
for(const [p,h] of Object.entries(legacyHashes)){
 const f=join(legacy,p),st=await lstat(f);if(!st.isFile()||st.size>2*1024*1024||await realpath(f)!==f)throw Error('Invalid frozen legacy asset '+p);
 const b=await readFile(f);if(digest(b)!==h)throw Error('Frozen legacy artifact mismatch '+p);legacyBytes.set(p,b);
}
// Only the two exact verified A09 assets. Never copy A09's diagnostic manifest or demo.
const a09=await realpath(a09Arg);
const a09Hashes={'outbox.mjs':'521c1e60d6f95c7c3bab4a59bc291e5d2527170fb05f65d2dba8b5df5385162d','strata_a09_signed_log.wasm':'3d9a6540f0800a42fa3b2215d875f7d570eb281ad9995a14a89d30199fb9ee84'};
const a09Bytes=new Map();
for(const [p,h] of Object.entries(a09Hashes)){
 const f=join(a09,p),st=await lstat(f);if(!st.isFile()||st.size>2*1024*1024||await realpath(f)!==f)throw Error('Invalid verified A09 asset '+p);
 const b=await readFile(f);if(digest(b)!==h)throw Error('A09 exact artifact mismatch '+p);a09Bytes.set(p,b);
}
const genesis=JSON.parse(loaded.get('genesis.json').toString('utf8'));
if(genesis.stage!=='s1-dev-candidate'||genesis.world_id!==bound.world||genesis.generator_digest!==digest(loaded.get('generator.txt'))||genesis.parameter_digest!==digest(loaded.get('params.txt'))||manifest.subarray(16,32).toString('ascii')!=='STRATA-S1-DEV001')throw Error('Official external S1 genesis receipt required');
// No output on failed validation; directory must be new.
await mkdir(out);
for(const [p,b] of loaded){await mkdir(dirname(join(out,p)),{recursive:true});await writeFile(join(out,p),b);}
for(const [src,dest] of [['s1.html','index.html'],['s1-app.mjs','s1-app.mjs'],['s1-state.mjs','s1-state.mjs'],['s1-input.mjs','s1-input.mjs'],['audio.mjs','audio.mjs'],['s1-notebook.mjs','s1-notebook.mjs'],['district-exploration.mjs','district-exploration.mjs']])await copyFile(join(here,src),join(out,dest));
for(const [p,b] of legacyBytes){const f=join(out,'legacy',p);await mkdir(dirname(f),{recursive:true});await writeFile(f,b);}
await mkdir(join(out,'storage'));for(const [p,b] of a09Bytes)await writeFile(join(out,'storage',p),b);
await writeFile(join(out,'bundle.json'),JSON.stringify(receipt,null,2));
await writeFile(join(out,'build.json'),JSON.stringify({stage:'s1-offline-candidate',commit:sha,world_id:bound.world,plan_hash:bound.planHash,producers:receipt.producers,network:'offline',storage:{sha:'eb5dce26048a5244f3135b7b0ac47738c75f62ea',artifact:15542580370,replicated:0,files:a09Hashes},sourceCatalog:catalog,legacy:{sha:'7a5521580a9bd46827551979e8a97fdab707c2a1',artifact:15535019624,files:legacyHashes},acceptance:'pending-browser-CI',assets:{...receipt.files,...Object.fromEntries(Object.entries(a09Hashes).map(([p,h])=>['storage/'+p,h])),...Object.fromEntries(await Promise.all(['index.html','s1-app.mjs','s1-state.mjs','s1-input.mjs','audio.mjs','s1-notebook.mjs','district-exploration.mjs'].map(async p=>[p,digest(await readFile(join(out,p)))])))}},null,2));
console.log('S1 candidate staged; requires real browser acceptance:',out);
