// Repackage ONLY the A10 client over the immutable 004 game bytes.
// This development-client regression is not the successor city's genesis.
import {readFile,writeFile,mkdir,readdir,lstat,copyFile,realpath} from 'node:fs/promises';
import {resolve,dirname,join,relative} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const digest=b=>createHash('sha256').update(b).digest('hex');
const [sourceArg,outArg]=process.argv.slice(2);
need(sourceArg&&outArg,'Usage: stage-development-client.mjs VERIFIED_004_SITE NEW_OUTPUT');
const source=await realpath(sourceArg),out=resolve(outArg),here=dirname(fileURLToPath(import.meta.url));
need(!out.startsWith(source+'/')&&out!==source,'Output overlaps regression source');
const baseBytes=await readFile(join(source,'build.json'));
need(digest(baseBytes)==='adaa916523e1cbd12de2bd61ad35ae115f4b79faf3c87e0ed9236bd9702e86d8','Wrong immutable 004 build receipt');
const base=JSON.parse(baseBytes),assets={...base.assets,...Object.fromEntries(Object.entries(base.legacy.files).map(([k,v])=>['legacy/'+k,v]))};
need(base.world_id==='347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b'&&Object.keys(assets).length===44,'Wrong regression world');
const all=[];
async function scan(dir){for(const name of await readdir(dir)){const f=join(dir,name),s=await lstat(f);need(!s.isSymbolicLink(),'Symlink in regression');if(s.isDirectory())await scan(f);else{need(s.isFile(),'Invalid regression file');all.push(relative(source,f));}}}
await scan(source);
need(all.length===46&&all.every(f=>f in assets||['build.json','bundle.json'].includes(f)),'Unexpected regression payload');
for(const [p,h] of Object.entries(assets))need(digest(await readFile(join(source,p)))===h,'Regression asset mismatch '+p);
const bundle=JSON.parse(await readFile(join(source,'bundle.json')));
for(const [p,h] of Object.entries(bundle.files))need(assets[p]===h,'Regression bundle mismatch');
const changed={'s1.html':'index.html','s1-app.mjs':'s1-app.mjs','runtime.mjs':'runtime.mjs','s1-notebook.mjs':'s1-notebook.mjs','district-exploration.mjs':'district-exploration.mjs','s1-route-tracker.mjs':'s1-route-tracker.mjs','regression-stream.mjs':'regression-stream.mjs','world-notes.mjs':'world-notes.mjs'};
const sha=execFileSync('git',['rev-parse','HEAD'],{cwd:here,encoding:'utf8'}).trim();
await mkdir(out);
for(const p of all){if(['build.json','bundle.json'].includes(p)||Object.values(changed).includes(p))continue;await mkdir(dirname(join(out,p)),{recursive:true});await copyFile(join(source,p),join(out,p));}
for(const [src,dest] of Object.entries(changed)){
 const data=await readFile(join(here,src));await writeFile(join(out,dest),data);base.assets[dest]=digest(data);
 if(dest in bundle.files)bundle.files[dest]=digest(data);
}
base.commit=sha;base.acceptance='pending-browser-CI';base.regression={artifact:15554383794,buildCommit:'e999197905f8b03193042ae8600257567bc104c4',world:base.world_id};
base.scope='development-client-on-immutable-004-not-successor-city';
await writeFile(join(out,'bundle.json'),JSON.stringify(bundle,null,2));
await writeFile(join(out,'build.json'),JSON.stringify(base,null,2));
console.log('PASS development client staged; all non-client 004 bytes preserved');
