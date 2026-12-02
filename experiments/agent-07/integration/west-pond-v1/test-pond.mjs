import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
const [wasm,carrier,source]=process.argv.slice(2);
if(!source)throw Error('usage: node test-pond.mjs WASM DEV-TERRAIN POND');
const terrain=JSON.parse(await readFile(carrier));
const bytes=await readFile(source);
const pond=JSON.parse(bytes);const hash=b=>createHash('sha256').update(b).digest('hex');
assert.equal(hash(bytes),'e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03');
const rec=k=>Buffer.from(terrain.chunks.find(c=>c.chunk.join()===k).record_b64,'base64');
const inputs=[Buffer.from(terrain.manifest_b64,'base64'),rec('-10,4'),rec('-9,4'),bytes];
const wb=await readFile(wasm);const {instance:{exports:e}}=await WebAssembly.instantiate(wb);
const f=k=>e['a07_pond_'+k];
const u=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const pkt=(r,fields=inputs)=>Buffer.concat([Buffer.from('WPD1'),u(r),...fields.flatMap(b=>[u(b.length),b])]);
function prepare(b){
 const p=f('reserve')(b.length);assert(p>0);new Uint8Array(e.memory.buffer,p,b.length).set(b);return f('prepare')();
}
const read=()=>Array.from({length:19},(_,i)=>f('read')(i));
const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
for(const i of [0,1,2,3]){
 const h=inputs.map(b=>Buffer.from(b));h[i][60]^=1;assert.notEqual(prepare(pkt(1,h)),0);
}
assert.notEqual(prepare(pkt(1,[inputs[0],inputs[2],inputs[1],inputs[3]])),0);
const pretend=structuredClone(pond);pretend.mixed_chunks[3].original_coarse_wet_height_water_flood_kind_flags[1][4]=0;
const stable=x=>x===null||typeof x!=='object'?JSON.stringify(x):Array.isArray(x)?'['+x.map(stable).join(',')+']':'{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+stable(x[k])).join(',')+'}';
const {content_sha256:ignored,...changed}=pretend;const {content_sha256:ignored2,...modifiedCell}=pretend.mixed_chunks[3];
pretend.mixed_chunks[3].content_sha256=hash(Buffer.concat([Buffer.from('STRATA/A03/west-pond-access-dev1\0chunk\0'),Buffer.from(stable(modifiedCell))]));
pretend.content_sha256=hash(Buffer.concat([Buffer.from('STRATA/A03/west-pond-access-dev1\0'),Buffer.from(stable(changed))]));
assert.notEqual(prepare(pkt(1,[...inputs.slice(0,3),Buffer.from(stable(pretend))])),0,'self-rehashed watered mask accepted');
assert.notEqual(prepare(Buffer.concat([pkt(1),Buffer.from([0])])),0);
assert.equal(prepare(pkt(1)),0);assert.equal(f('validate')(1),0);
assert.equal(f('commit')(1),0);assert.equal(read()[8],0);assert.notEqual(step(),0);
assert.equal(f('rollback')(1),0);assert.equal(read()[8],0);assert.notEqual(prepare(pkt(1)),0);
assert.equal(prepare(pkt(2)),0);assert.equal(f('commit')(2),0);assert.equal(f('seal')(2),0);
const initial=read();assert.deepEqual(initial.slice(8,14),[1,8,2,0,1,1]);
const grids=new Map(pond.mixed_chunks.map(q=>[q.chunk_xz.join(),q.surface_y_cm_row_major]));
for(const x of [-10,-9]){const b=rec([x,4].join());grids.set([x,4].join(),Array.from({length:121},(_,i)=>Number(b.readBigInt64LE(87+8*i))));}
function natural(x,z){
 const a=Math.floor(x/100),b=Math.floor(z/100),h=grids.get([a,b].join());assert(h);
 const gx=(x-a*100)/10,gz=(z-b*100)/10,ix=Math.min(9,Math.floor(gx)),iz=Math.min(9,Math.floor(gz)),u=gx-ix,v=gz-iz,k=iz*11+ix;
 const [Y,B,C,D]=[k,k+1,k+11,k+12].map(i=>h[i]/100);
 return u+v<=1?Y+(B-Y)*u+(C-Y)*v:D+(B-D)*(1-v)+(C-D)*(1-u);
}
let distance=0,ground=0,rise=0,seam=null;
function go(x,z,tol=.025){
 for(let tick=0;tick<4000;tick++){
  const p=read(),dx=x-p[0],dz=z-p[2],d=Math.hypot(dx,dz);
  if(d<=tol){assert.equal(p[3],1);return p;}
  assert.equal(step(.58*dx/d,.58*dz/d),0);
  const q=read(),h=Math.hypot(q[0]-p[0],q[2]-p[2]);const y=Math.abs(q[1]-p[1]);
  assert(q[5]===p[5]+1&&q[3]===1&&q[6]===0&&q[7]===0&&h<=.065&&y<=.12,
    'walk or safe boundary stopped ordinary motion '+JSON.stringify({p,q,x,z}));
  const diff=Math.abs(q[1]-natural(q[0],q[2]));assert(diff<.12);
  ground=Math.max(ground,diff);rise=Math.max(rise,y);distance+=h;
  if(seam===null&&p[2]>=400&&q[2]<400)seam={from:p.slice(0,3),to:q.slice(0,3),tick:q[5],verticalStepM:y};
 }
 throw Error('exact path time budget');
}
go(-924.63,400.15);
const roadEnd=go(-900.38,400.15);
const joint=go(-900.38,399.6);
go(-900,398.7);
const parent=go(-900,370);
assert.equal(parent[13],3);
assert.equal(prepare(pkt(3)),0);assert.equal(f('validate')(3),0);assert.equal(f('commit')(3),0);
assert.deepEqual(read(),parent);assert.notEqual(step(),0);assert.equal(f('rollback')(3),0);
assert.deepEqual(read(),parent);assert.notEqual(prepare(pkt(3)),0);
assert.equal(prepare(pkt(4)),0);assert.equal(f('commit')(4),0);assert.deepEqual(read(),parent);assert.equal(f('seal')(4),0);
const q=read();assert.equal(q[4],4);q[4]=parent[4];assert.deepEqual(q,parent);
const end=go(-900,315.35,.027);
assert(seam&&end[13]===3&&distance>108&&distance<112);
assert(end[2]-end[17]>12.0);
let held=null;
for(let i=0;i<20;i++){
 const p=read();assert.equal(step(0,-.58),0);const q=read();
 if(q[7]===1){assert.deepEqual(q.slice(0,7),p.slice(0,7));held=q;break;}
}
assert(held,'attempt to enter uncertified bank was not refused');
for(let i=0;i<60;i++){assert.equal(step(0,-.58),0);assert.deepEqual(read(),held);}
// Quantized eyeray against exact mixed C1 triangle partitions. Sample all
// intersections with X/Z grid and x+z diagonals so linear interval endpoint
// bounds prove clearance continuously along the actual ray (small endpoint inset).
const [x0,y0,z0]=end.slice(0,3),[x1,y1,z1]=end.slice(14,17);
const x=x1-x0,z=z1-z0;
const hits=[0,1];
for(const [a,b] of [[x0,x],[z0,z],[x0+z0,x+z]]){
 if(Math.abs(b)<1e-10)continue;
 for(let k=Math.floor(Math.min(a,a+b)/10);k<=Math.ceil(Math.max(a,a+b)/10);k++){
  const u=(10*k-a)/b;if(u>0&&u<1)hits.push(u);
 }
}
const minEyeLine=Math.min(...hits.map(t=>y0+1.65+(y1-y0-1.65)*t-natural(x0+x*t,z0+z*t)));
// The actual standing surface target is only 9.1cm over the exact
// sampled near-shore bed; require a real margin below this source minimum.
assert(minEyeLine>0.08,'authored water eye target occluded, min gap '+minEyeLine);
console.log(JSON.stringify({status:'PASS',wasmSha256:hash(wb),initial,roadEnd,joint,seam,end,held,
 distanceM:distance,maxGroundResidualM:ground,maxVerticalTickM:rise,eyeLineMinAboveTerrainM:minEyeLine,
 noRecovery:end[6]===0,rollback:true,sourceScope:'only final authenticated street segment plus natural bank approach; no city buildings/swimming or browser'}));
