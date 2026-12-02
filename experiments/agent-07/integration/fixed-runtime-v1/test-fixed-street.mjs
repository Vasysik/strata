// Exact AGC4 controller street route. No renderer or road solids are staged.
import { readFile } from 'node:fs/promises';
import { strict as assert } from 'node:assert';
import { join } from 'node:path';
import { createHash } from 'node:crypto';

const [wasmPath,terrainPath,indexPath,parcelDir,roadPath,overlayPath] = process.argv.slice(2);
if(!overlayPath)throw Error('usage: node test-rational-street.mjs AGC4.wasm DEV-TERRAIN.json ENSEMBLE-INDEX.json PARCELS-DIR RATIONAL-STREET.json EXACT-APARTMENTS.json');
const hash=b=>createHash('sha256').update(b).digest('hex');
const pin={
  road:'dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c',
  roadContent:'edc3e3009c515ecaadde19e0e9a6b660434d4582bfa2e5d7d12dd2013b22c0e8',
  index:'188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3',
  terrain:'b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896',
};
function exactRoad(bytes){
  assert.equal(hash(bytes),pin.road,'road guidance must be exact pinned source bytes');
  const road=JSON.parse(bytes);
  assert.equal(road.content_sha256,pin.roadContent);
  assert.deepEqual(road.centerline_xz_cm,[[-101250,48750],[-97250,49750],[-94750,49250],[-88750,43750]]);
  return road;
}
const rawRoad=await readFile(roadPath);
const roadBytes=rawRoad.at(-1)===10?rawRoad.subarray(0,-1):rawRoad;
const invalidRoad=Buffer.from(roadBytes);invalidRoad[60]^=1;
assert.throws(()=>exactRoad(invalidRoad));
const road=exactRoad(roadBytes);
const indexBytes=await readFile(indexPath);
assert.equal(hash(indexBytes),pin.index);
const index=JSON.parse(indexBytes);
const terrain=JSON.parse(await readFile(terrainPath,'utf8'));
assert.equal(terrain.content_sha256,pin.terrain);
const manifest=Buffer.from(terrain.manifest_b64,'base64');
const tiles=new Map(terrain.chunks.map(c=>{
  const bytes=Buffer.from(c.record_b64,'base64');
  assert.equal(bytes.length,1057);
  assert.equal(hash(bytes),c.raw_sha256);
  return [c.chunk.join(','),bytes];
}));
const overlay=await readFile(overlayPath);
assert.equal(hash(overlay),'be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2');
const tower='6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f';
const wasmBytes=await readFile(wasmPath);
const wasmSha=hash(wasmBytes);
const {instance:{exports:e}}=await WebAssembly.instantiate(wasmBytes);

const spans=new Map([[-11,[-1100,-970]],[-10,[-1000,-880]],[-9,[-900,-700]]]);
const inputs=new Map();
for(const [west,[lo,hi]] of spans){
  const rows=index.parcels.filter(b=>{
    const [x,z,X,Z]=b.bounds_xz_numerator_cm;
    return x<=hi*1e8&&X>=lo*1e8&&z<=600*1e8&&Z>=400*1e8;
  });
  const needed=new Set(rows.flatMap(b=>b.required_closed_terrain_chunks.map(t=>t.join(','))));
  for(const x of [west,west+1])for(const z of [4,5])needed.add([x,z].join(','));
  const terrainRecords=Array.from(needed).map(k=>{const b=tiles.get(k);assert(b,k);return b;});
  assert.equal(terrainRecords.length,west===-11?4:5);
  const raw=await Promise.all(rows.map(async row=>{
    const b=await readFile(join(parcelDir,row.parcel_id+'.json'));
    assert.equal(hash(b),row.raw_sha256);
    return b;
  }));
  inputs.set(west,{raw,terrainRecords,tower:rows.some(r=>r.parcel_id===tower)});
}
const u32=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const i64=n=>{const b=Buffer.alloc(8);b.writeBigInt64LE(BigInt(n));return b;};
const b32=h=>Buffer.from(h,'hex');
const rec=b=>[u32(b.length),b];
function packet(rev,west){
  const source=inputs.get(west);
  return Buffer.concat([Buffer.from('AGC4'),b32(index.planning_context),b32(index.ensemble_content_sha256),
    b32(pin.index),u32(rev),i64(west),u32(0),u32(1),...rec(manifest),u32(source.terrainRecords.length),
    ...source.terrainRecords.flatMap(rec),u32(source.raw.length),...source.raw.flatMap(rec),...(source.tower?rec(overlay):[])]);
}
function prepare(rev,west){
  const b=packet(rev,west);
  const ptr=e.a07_interior_reserve(b.length);
  assert(ptr>0);
  new Uint8Array(e.memory.buffer,ptr,b.length).set(b);
  return e.a07_interior_prepare();
}
const pose=()=>Array.from({length:14},(_,j)=>e.a07_interior_read(j));
const xyz=p=>p.slice(0,3);
function naturalY(x,z){
  const cx=Math.floor(x/100),cz=Math.floor(z/100);
  const b=tiles.get([cx,cz].join(','));
  assert(b,'path left the exact source tile set');
  const gx=(x-cx*100)/10,gz=(z-cz*100)/10;
  const ix=Math.min(9,Math.floor(gx)),iz=Math.min(9,Math.floor(gz));
  const s=gx-ix,t=gz-iz,k=iz*11+ix;
  const h=i=>Number(b.readBigInt64LE(87+8*i))/100;
  const [a,c,d,f]=[h(k),h(k+1),h(k+11),h(k+12)];
  return s+t<=1 ? a+(c-a)*s+(d-a)*t : f+(c-f)*(1-t)+(d-f)*(1-s);
}

assert.equal(prepare(1,-11),0,'certified west boundary rejected');
assert.equal(e.a07_interior_validate(1),0);
assert.equal(e.a07_interior_commit(1),0);
assert.equal(e.a07_interior_read(8),0,'initial provisional state leaked');
assert.equal(e.a07_interior_seal(1),0);
const start=pose();
assert.equal(start[5],0);
assert.equal(start[3],1);
assert.equal(start[6],0);
assert.equal(start[10],3132);
assert.deepEqual(start.slice(12),[1,48]);
assert.notEqual(prepare(2,-9),0,'non-overlapping initial jump to east accepted');

const swaps=[];
function switchAt(west,rev){
  const old=pose();
  assert.equal(prepare(rev,west),0,'seam preparation failure '+JSON.stringify({old,west,rev}));
  assert.equal(e.a07_interior_validate(rev),0);
  assert.equal(e.a07_interior_commit(rev),0);
  assert.deepEqual(pose(),old,'seam provisional state leak');
  if(west===-9){
    assert.equal(e.a07_interior_rollback(rev),0);
    assert.deepEqual(pose(),old,'overlay rollback did not restore attached view');
    assert.notEqual(prepare(rev,west),0,'rolled-back removal revision reused');
    ++rev;
    assert.equal(prepare(rev,west),0);
    assert.equal(e.a07_interior_commit(rev),0);
    assert.deepEqual(pose(),old,'second provisional removal leaked');
  }
  assert.equal(e.a07_interior_seal(rev),0);
  const next=pose();
  for(const k of [0,1,2,3,5,6,8,11])assert.equal(next[k],old[k],'physical state reset at seam field '+k);
  assert.equal(next[10],west===-10?3516:500);
  assert.deepEqual(next.slice(12),west===-10?[1,392]:[0,0]);
  swaps.push({oldOverlay:old.slice(12),nextOverlay:next.slice(12),rollbackChecked:west===-9,old:old[9],next:next[9],feet:xyz(next),tick:next[5],colliders:[old[10],next[10]],exactPose:true});
}
const path=road.centerline_xz_cm.map(([x,z])=>[x/100,z/100]);
function crossTrack(q,a,b){
  const vx=b[0]-a[0],vz=b[1]-a[1],len=Math.hypot(vx,vz);
  return Math.abs((q[0]-a[0])*vz-(q[2]-a[1])*vx)/len;
}
const checkpoints=[{index:0,feet:xyz(start),tick:start[5],window:start[9]}];
assert(Math.hypot(start[0]-path[0][0],start[2]-path[0][1])<=.12,'spawn not on certified centerline origin');
let len=0, maxCrossTrack=0, maxGroundResidual=0,maxVerticalStep=0,worstTerrainPose=null;
for(let j=1;j<path.length;j++){
  const target=path[j];let done=false,stall=0;
  for(let i=0;i<6000;i++){
    const p=pose(),dx=target[0]-p[0],dz=target[1]-p[2],d=Math.hypot(dx,dz);
    if(p[9]===-11&&p[0]>=-985) switchAt(-10,2);
    if(p[9]===-10&&p[0]>=-894) switchAt(-9,3);
    if(d<=.075){done=true;break;}
    if(e.a07_interior_advance(16666667n,.58*dx/d,.58*dz/d,0)!==0)
      throw Error('AGC4 rejects motion at segment '+j+': '+JSON.stringify(p));
    const q=pose(),h=Math.hypot(q[0]-p[0],q[2]-p[2]),v=Math.abs(q[1]-p[1]);
    const err={segment:j,station:target,previous:xyz(p),feet:xyz(q),window:q[9],tick:q[5]};
    assert(q[5]===p[5]+1&&q[6]===0&&q[7]===0&&q[8]===1,'tick lost, blocked, or recovery '+JSON.stringify(err));
    assert(q[3]===1&&h<=.065&&v<=.12,'ground or physical movement envelope '+JSON.stringify(err));
    const cross=crossTrack(q,path[j-1],target);
    const res=Math.abs(q[1]-naturalY(q[0],q[2]));
    assert(cross<=.14,'road centerline left '+JSON.stringify({...err,cross}));
    assert(res<=.12,'feet not close to original C1 ground '+JSON.stringify({...err,res}));
    if(res>maxGroundResidual){maxGroundResidual=res;worstTerrainPose=xyz(q);}
    len+=h;maxCrossTrack=Math.max(maxCrossTrack,cross);maxVerticalStep=Math.max(maxVerticalStep,v);
    stall=h<.0007?stall+1:0;
    if(stall>=30)throw Error('controller cannot advance on source centerline '+JSON.stringify(err));
  }
  assert(done,'source station not reached '+JSON.stringify({target,pose:pose()}));
  const q=pose();checkpoints.push({index:j,feet:xyz(q),tick:q[5],window:q[9]});
}
const end=pose();
assert.equal(end[9],-9);assert.equal(swaps.length,2);
const sourceLength=path.slice(1).reduce((n,p,j)=>n+Math.hypot(p[0]-path[j][0],p[1]-path[j][1]),0);
assert(Math.abs(len-sourceLength)<.40,'travel did not follow the actual polyline');
console.log(JSON.stringify({status:'PASS',scope:'AGC4 original C1 pavement route with fixed overlay mounting and removal; no renderer',
  exactWasmSha256:wasmSha,roadRawSha256:pin.road,sourceLength,actualLength:len,ticks:end[5],
  zeroRecoveries:end[6]===0,stages:swaps,checkpoints,
  maxCrossTrack,maxGroundResidual,maxVerticalStep,worstTerrainPose},null,2));
