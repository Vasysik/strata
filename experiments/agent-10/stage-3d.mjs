import {readFile,mkdir,writeFile,copyFile,stat} from 'node:fs/promises';
import {resolve,dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
function stageEngine(source){
 const once=(needle,replacement)=>{if(source.split(needle).length!==2)throw Error("Legacy engine anchor changed: "+needle.slice(0,80));source=source.replace(needle,replacement);};
 const range=(from,to,replacement)=>{const a=source.indexOf(from),b=source.indexOf(to,a);if(a<0||b<=a||source.indexOf(from,a+1)>=0)throw Error("Legacy engine section changed");source=source.slice(0,a)+replacement+"\n"+source.slice(b);};
 range("addEventListener('keydown',e=>","const id=globalThis.crypto",`// A10 owns browser input; engine movement/rendering remains unchanged.
let a10Fov=72;
window.A10_ENGINE={
 start(){entered=true;keys.clear();},
 pause(){entered=false;keys.clear();},
 input(codes){keys.clear();if(entered)for(const code of codes)keys.add(code);},
 look(dx,dy){if(entered){yaw+=dx*.0028;pitch=clamp(pitch-dy*.0028,-1.45,1.45);}},
 quality(value){if([2,3,4].includes(value)){pixel=value;resize();}},
 fov(value){if(Number.isFinite(value)&&value>=55&&value<=100)a10Fov=value;},
 get pose(){return {...pos,yaw,pitch};},
 get renderer(){return soft?'CPU':'WebGL2';},
 get core(){return wasm?'legacy Rust/WASM height':'legacy JS height';}
};`);
 range("const id=globalThis.crypto","let avatar=upload",`// Legacy networking intentionally removed in staged offline preview.
const peers=new Map(),links=new Set();`);
 once("perspective(Math.PI/2.5,canvas.width/canvas.height,.12,450)","perspective(a10Fov*Math.PI/180,canvas.width/canvas.height,.12,450)");
 once("F=H*.5/Math.tan(Math.PI/5)","F=H*.5/Math.tan(a10Fov*Math.PI/360)");
 return source;
}
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../..');
const out=process.argv[2]&&resolve(process.argv[2]);if(!out)throw Error('Usage: node stage-3d.mjs NEW_OUTPUT_DIRECTORY [A04_JSON]');
const raw=await readFile(join(root,'prototype/game.js'));
const blob=createHash('sha1').update('blob '+raw.length+'\0').update(raw).digest('hex');
if(blob!=='bec2416745ef7b95630b677a20a2abef47de9977')throw Error('Legacy engine changed; review staging anchors and update pinned blob explicitly');
const code=stageEngine(raw.toString('utf8'));new Function(code);
await mkdir(out,{recursive:false});
await mkdir(join(out,'core'));
for(const [src,dest] of [['preview.html','index.html'],['preview.mjs','preview.mjs'],['preview-state.mjs','preview-state.mjs'],['audio.mjs','audio.mjs']])await copyFile(join(here,src),join(out,dest));
await writeFile(join(out,'game.js'),code);
for(const candidate of ['prototype/core/strata_core.wasm','prototype/core/target/wasm32-unknown-unknown/release/strata_core.wasm']){
 try{if((await stat(join(root,candidate))).isFile()){await copyFile(join(root,candidate),join(out,'core/strata_core.wasm'));break;}}catch(e){if(e.code!=='ENOENT')throw e;}
}
const archivePath=process.argv[3]?resolve(process.argv[3]):join(here,'history-a04.json');
const data=await readFile(archivePath);if(data.length>2000000)throw Error('A04 export too large');JSON.parse(data.toString('utf8'));await writeFile(join(out,'history.json'),data);
await writeFile(join(out,'build.json'),JSON.stringify({stage:'legacy-offline-3d',sourceBlob:blob,canonical:false,history:process.argv[3]?'supplied-export':'pinned-A04-ci-projection'},null,2));
console.log('Staged offline legacy preview:',out);
