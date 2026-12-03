import fs from 'node:fs/promises';import {pathToFileURL} from 'node:url';import path from 'node:path';import assert from 'node:assert/strict';import {createHash} from 'node:crypto';
const base=path.resolve(process.argv[2],'unified/player');const url=f=>pathToFileURL(path.join(base,f)),sha=b=>createHash('sha256').update(b).digest('hex');
const {openGroundRegions,verifyGroundSeam}=await import(url('frontier/region-ground.mjs'));const {makeGround,combineFrontier}=await import(url('frontier/frontier-projection.mjs'));
const {candidate,inTransferRange}=await import(url('frontier/frontier-bridge.mjs'));
const raw=await fs.readFile(url('successor-input/dev-terrain.json'));assert.equal(sha(raw),'67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c');
const cc=JSON.parse(raw);const gen=await openGroundRegions(new Uint8Array(await fs.readFile(url('frontier/nature.wasm'))));const [page,south]=await Promise.all([gen.request(-1,0),gen.request(-1,-1)]);assert.equal(verifyGroundSeam(south,page),41);
const original=cc.chunks.filter(c=>c.chunk[0]===-11).map(c=>{const [x,z]=c.chunk,bytes=Buffer.from(c.record_b64,'base64');assert.equal(sha(bytes),c.raw_sha256);return{x,z,bytes}});
const body={west:-12,tiles:original,regional:[page.sourceBytes,page.waterBytes,south.waterBytes]};
const mesh=makeGround(body),verts=new Map(),add=(k,v)=>{if(verts.has(k))assert.equal(verts.get(k),v);verts.set(k,v)};
const srcIdx=(x,z)=>(((z*41)+(x+40))*32+68);
const dv=new DataView(page.sourceBytes.buffer,page.sourceBytes.byteOffset,page.sourceBytes.byteLength);
for(const c of mesh){assert.equal(c.data.length,4200);for(let z=0;z<=10;z++)for(let x=0;x<=10;x++){
 const gx=c.x*10+x,gz=c.z*10+z,idx=z*11+x;
 add(gx+':'+gz,c.ys[idx]);if(x%10===0&&z%10===0)assert.equal(c.ys[idx],10*dv.getInt32(srcIdx(gx/10,gz/10),true));
}}
assert.equal(verts.size,31*21);let max=0,changed=0;
for(const t of original)for(let j=0;j<=10;j++){const v=verts.get('-110:'+(t.z*10+j)),y=10*Number(t.bytes.readBigInt64LE(87+8*j*11));assert.equal(v,y);
 const i=srcIdx(-11,t.z),a=dv.getInt32(i,true),b=dv.getInt32(i+41*32,true),diff=v-(a*(10-j)+b*j);max=Math.max(max,Math.abs(diff));if(diff)changed++;}
assert.equal(max,8);assert.equal(changed,16);assert.equal(mesh.length,6);
assert.equal(candidate(-12,-1072,-1,525,1,1,0),null);assert.equal(candidate(-12,-1085,-1,525,1,1,0),-13);
for(const [mat,g]of [[3,1],[1,0],[2,1]])assert.equal(candidate(-12,-1085,-1,525,mat,g,0),null);
assert.equal(inTransferRange(-12,-13,-1088,525,1,1,-1,0),true);assert.equal(inTransferRange(-12,-13,-1088,525,1,1,1,0),false);
const retained={verts:new Float32Array(0),chunks:[],sourceHashes:[]},result=await combineFrontier(retained,body);
const meshSha=sha(new Uint8Array(result.verts.buffer));assert.equal(result.chunks.length,6);assert.equal(result.verts.length,25200);
console.log(JSON.stringify({meshSha,sourceHashes:result.sourceHashes,originalReusedRimHeights:21,maxExactAdjustmentDeciCm:max,changedWithinRim:changed,exteriorSamples:verts.size,sourceTriangles:1200,testOnly:'producer-derived six-cell render input, not a game route'}));
