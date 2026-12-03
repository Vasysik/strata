import fs from 'node:fs/promises';import {createHash} from 'node:crypto';import assert from 'node:assert/strict';import {pathToFileURL} from 'node:url';import path from 'node:path';
const [base]=process.argv.slice(2),u=n=>pathToFileURL(path.resolve(base,n));const {openGroundRegions}=await import(u('region/region-ground.mjs'));
const read=async n=>new Uint8Array(await fs.readFile(u(n))),sha=b=>createHash('sha256').update(b).digest('hex');
const carrier=await read('successor-input/dev-terrain.json');assert.equal(sha(carrier),'67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c');
const cc=JSON.parse(new TextDecoder().decode(carrier)),gen=await openGroundRegions(await read('region/nature.wasm')),p=await gen.request(-1,0);
const samples=new Map();for(const t of cc.chunks.filter(i=>i.chunk[0]===-11)){
 assert.equal(t.source_A03_tile_sha256,p.natureSha256);const b=Buffer.from(t.record_b64,'base64');assert.equal(sha(b),t.raw_sha256);
 for(let j=0;j<=10;j++){
 const z=t.chunk[1]*10000+j*1000,x=-110000,zr=z-Number(p.originCm[1]),xr=x-Number(p.originCm[0]);
 const idx=Math.floor(zr/10000)*41+Math.floor(xr/10000),fz=zr%10000;
 assert.equal(xr%10000,0);
 const H=n=>p.localPositionsCm[(idx+n)*3+1];
 const a03TenThousandthCm=H(0)*(10000-fz)+H(41)*fz,oldCm=Number(b.readBigInt64LE(87+8*j*11));
 samples.set(z,(a03TenThousandthCm-10000*oldCm)/10000);
 }}
const rows=[...samples.entries()].sort((a,b)=>a[0]-b[0]),err=Math.max(...rows.map(r=>Math.abs(r[1])));assert.equal(rows.length,21);assert(err>0&&err<1);
console.log(JSON.stringify({xCm:-110000,zRangeCm:[rows[0][0],rows.at(-1)[0]],vertices:rows.length,notExactlyCoincident:rows.filter(r=>r[1]!==0).length,maxGapCm:err,edgeSamplesCm:rows,source:p.natureSha256,scope:'actual unchanged west edge sub-centimetre discrepancies; no city handoff claimed'}));

