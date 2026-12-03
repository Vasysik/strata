import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile} from "node:fs/promises";
import {openGroundRegions,regionAt,verifyGroundSeam} from "./region-ground.mjs";
const hash=b=>createHash("sha256").update(b).digest("hex");
const [wasmPath,westPath]=process.argv.slice(2);
if(!wasmPath)throw Error("usage: node check-region-ground.mjs nature_wasm.wasm [exact-west-dev-terrain.json]");
const wasm=new Uint8Array(await readFile(wasmPath));
const broken=wasm.slice();broken[broken.length-1]^=1;
await assert.rejects(openGroundRegions(broken),/unadmitted/);
const world=await openGroundRegions(wasm);
assert.deepEqual(regionAt(-1n,-400000n),[-1,-1]);
assert.deepEqual(regionAt(-400001n,400000n),[-2,1]);
assert.deepEqual(regionAt(-2474993n*400000n,2474993n*400000n-1n),[-2474993,2474992]);
for(const n of [NaN,0.5,-2474994,2474993])await assert.rejects(world.request(n,0),/domain/);
assert.throws(()=>regionAt(0n,-2474993n*400000n-1n),/domain/);
const coords=[[-1,0],[0,0],[0,1],[-1,1],[-2,1],[-2,0],[2474992,-2474993]];
const existing=new Set(["0,0","-1,0","1,0","15,-1","16,-1"]);
const pages=new Map(),reports=[];
let checkedFaces=0,nonflatFaces=0,seamVertices=0,seamNeighbors=0,splitWaterEdges=0,flagsEdges=0,sourceChannels=0,domainExitEdges=0;
for(const [x,z] of coords){
  const page=await world.request(x,z);pages.set([x,z].join(),page);
  const a=page.localPositionsCm,idx=page.triangles;
  assert.equal(idx.length,3200*3);assert.equal(a.length,1681*3);
  assert.deepEqual(page.originCm,[BigInt(x)*400000n,BigInt(z)*400000n]);
  const v=new DataView(page.sourceBytes.buffer,page.sourceBytes.byteOffset,page.sourceBytes.byteLength);
  const hh=[];
  for(let i=0;i<1681;i++){assert.deepEqual([...a.slice(i*3,i*3+3)],[i%41*10000,v.getInt32(68+32*i,true),Math.floor(i/41)*10000]);hh.push(a[i*3+1]);}
  for(let i=0;i<idx.length;i+=3){
    const p=idx[i]*3,q=idx[i+1]*3,r=idx[i+2]*3,dx=a[q]-a[p],dz=a[q+2]-a[p+2],ex=a[r]-a[p],ez=a[r+2]-a[p+2];
    assert.equal(dz*ex-dx*ez,10000**2,"consistent positive Y winding, fixed area");
    const j=Math.floor(i/6),base=Math.floor(j/40)*41+j%40;
    assert.deepEqual([...idx.slice(i,i+3)],i%6===0?[base,base+41,base+1]:[base+1,base+41,base+42]);
    if(a[p+1]!==a[q+1]||a[p+1]!==a[r+1])nonflatFaces++;
    checkedFaces++;
  }
  assert(Math.max(...hh)>Math.min(...hh),"unexpected constant test region");
  reports.push({coordinate:[x,z],sourceSha256:page.natureSha256,waterSha256:page.waterSha256,heightCm:[Math.min(...hh),Math.max(...hh)],previouslyNotExported:!existing.has([x,z].join())});
}
assert.equal(pages.get("-1,0").natureSha256,"8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7");
assert.equal(pages.get("0,0").natureSha256,"9dc157160bf151945e7d7c23ef6b03f69273703adeed61d1e51145b9df9e1e86");
assert.equal(new Set(reports.map(p=>p.sourceSha256)).size,coords.length);
const waterEdges=new Set();
for(const page of pages.values()){
  for(const [dx,dz] of [[1,0],[0,1]]){
    const next=pages.get([page.rx+dx,page.rz+dz].join());if(!next)continue;
    seamVertices+=verifyGroundSeam(page,next);assert.equal(verifyGroundSeam(next,page),41);seamNeighbors++;
  }
  const channels=JSON.parse(new TextDecoder().decode(page.waterBytes)).channel_edges;
  for(const [x,y,z,tx,ty,tz,width,flow,kind,flags] of channels){
    assert.equal([x,z,tx,tz].every(Number.isSafeInteger),true);
    assert.deepEqual(regionAt(BigInt(x),BigInt(z)),[page.rx,page.rz]);
    const cell=(p,wx,wz)=>((wz-Number(p.originCm[1]))/10000)*41+(wx-Number(p.originCm[0]))/10000;
    const i=cell(page,x,z),ofs=68+32*i,v=new DataView(page.sourceBytes.buffer,page.sourceBytes.byteOffset,page.sourceBytes.byteLength);
    assert.equal(v.getInt32(ofs,true),y);assert.equal(v.getUint8(ofs+30),kind);assert.equal(v.getUint8(ofs+31),flags);
    assert.equal(v.getUint32(ofs+8,true),flow);assert.equal(v.getUint16(ofs+22,true),width);
    assert.equal(v.getInt8(ofs+28)*10000,tx-x);assert.equal(v.getInt8(ofs+29)*10000,tz-z);
    assert(ty<y,"non-downhill source flow");const k=[x,z].join();assert(!waterEdges.has(k));waterEdges.add(k);sourceChannels++;
    const nx=Math.floor(tx/400000),nz=Math.floor(tz/400000);
    if([nx,nz].some(n=>n< -2474993||n>2474992)){
      assert.throws(()=>regionAt(BigInt(tx),BigInt(tz)),/outside approved/);domainExitEdges++;continue;
    }
    const dst=pages.get(regionAt(BigInt(tx),BigInt(tz)).join());if(!dst||dst===page)continue;
    assert.equal(dst.localPositionsCm[cell(dst,tx,tz)*3+1],ty,"edge ends at wrong neighbor elevation");splitWaterEdges++;
    if(flags!==0)flagsEdges++;
  }
}
assert(seamNeighbors>=7&&splitWaterEdges>0&&nonflatFaces>0);
const p=pages.get("-1,0"),q=pages.get("0,0");
const mutant={...q,sourceBytes:q.sourceBytes.slice()};mutant.sourceBytes[68+31]^=1;
assert.throws(()=>verifyGroundSeam(p,mutant),/source edge/);
const warped={...q,localPositionsCm:q.localPositionsCm.slice()};warped.localPositionsCm[1]++;
assert.throws(()=>verifyGroundSeam(p,warped),/mesh edge/);
assert.throws(()=>verifyGroundSeam(p,pages.get("0,1")),/orthogonal/);
const reload=await openGroundRegions(wasm);
for(const [x,z] of [...coords].reverse()){
  const a=pages.get([x,z].join()),b=await reload.request(x,z);
  assert.equal(a.natureSha256,b.natureSha256);assert.equal(a.waterSha256,b.waterSha256);
  assert.deepEqual(a.localPositionsCm,b.localPositionsCm);assert.deepEqual(a.triangles,b.triangles);
}
let westC1VertexParity=0;
if(westPath){
  const raw=await readFile(westPath);assert.equal(hash(raw),"67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c");
  const carrier=JSON.parse(raw);assert.equal(carrier.official_world,false);assert.deepEqual(carrier.rect_chunk,[-11,4,-8,5]);
  for(const item of carrier.chunks){
    const rec=Buffer.from(item.record_b64,"base64"),[cx,cz]=item.chunk;
    assert.equal(hash(rec),item.raw_sha256);assert.equal(rec.length,1057);
    assert.equal(item.source_A03_tile_sha256,p.natureSha256);assert.equal(Number(rec.readBigInt64LE(34)),cx);assert.equal(Number(rec.readBigInt64LE(42)),cz);
    for(let j=0;j<11;j++)for(let i=0;i<11;i++){
      const x=cx*10000+i*1000-Number(p.originCm[0]),z=cz*10000+j*1000-Number(p.originCm[1]);
      const n=Math.floor(z/10000)*41+Math.floor(x/10000),u=x%10000,v=z%10000;
      const h=d=>p.localPositionsCm[(n+d)*3+1];const [a,b,c,d]=[h(0),h(1),h(41),h(42)];
      const y=Math.floor((u+v<=10000?a*(10000-u-v)+b*u+c*v:b*(10000-v)+c*(10000-u)+d*(u+v-10000))/10000);
      assert.equal(Number(rec.readBigInt64LE(87+8*(j*11+i))),y);westC1VertexParity++;
    }
  }
  assert.equal(westC1VertexParity,968);
}
console.log(JSON.stringify({schema:"A03/GROUND-PAGE/DEV1/CHECK",sourceRevision:"abb22b4b014b0c7b4fa5cf1818a21738b3a61c8d",wasmSha256:q.wasmSha256,
  regions:reports,checkedFaces,nonflatFaces,seamNeighbors,seamVertices,sourceChannels,splitWaterEdges,flagsEdges,domainExitEdges,westC1VertexParity,replayed:coords.length,
  scope:"data and noncanonical triangle geometry only; no A10 draw, A07 terrain admission, full drainage or infinite playable city"},null,2));
