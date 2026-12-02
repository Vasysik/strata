import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
const [wasm,carrier,indexPath,parcelDir,heavyPath,henPath,cutPath,lowerPath,upperPath,routePath,packetDir]=process.argv.slice(2);
if(!routePath)throw Error('usage: node test-unified.mjs WASM CARRIER INDEX PARCELS HEAVY HEN CUT LOWER UPPER ROUTE [PACKETS]');
const sha=b=>createHash('sha256').update(b).digest('hex');
const ix=await readFile(indexPath),r=await readFile(routePath);
assert.equal(sha(ix),'188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3');
const index=JSON.parse(ix);
assert.equal(sha(r),'428702e5ea3bbac251a788a5f518531d17231d06549451cd7f46a5da42ffffdc');
const route=JSON.parse(r);
assert.equal(route.content_sha256,'d5bce24290137e7a5a899d528c4c5a62867b26d3790a8eaa17292f7df8e9b95d');
const way=route.retained_C1_center_witness_xzy_cm.map(([x,z])=>[x/100,z/100]);
assert.deepEqual(way,[[-1000,512.49],[-1000,525],[-1000,550],[-1000,575],[-1000,599],[-975,599],[-950,599],[-925,599],[-900,599],[-900,575],[-875,550],[-875,525],[-875,512.5]]);
const terrain=JSON.parse(await readFile(carrier));
const manifest=Buffer.from(terrain.manifest_b64,'base64');
const select=[heavyPath,henPath,cutPath,lowerPath,upperPath];
const [heavy,hen,cut,lower,upper]=await Promise.all(select.map(b=>readFile(b)));
assert.equal(sha(heavy),'be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2');
assert.equal(sha(hen),'319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32');
assert.equal(sha(cut),'c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9');
assert.equal(sha(lower),'0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b');
assert.equal(sha(upper),'fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305');
const historic=JSON.parse(hen),tower=JSON.parse(heavy);
const spans=new Map([[-11,[-1100,-970]],[-10,[-995,-900]],[-9,[-910,-700]]]);
const windows=new Map();
for(const [w,[lo,hi]] of spans){
 const rows=index.parcels.filter(({bounds_xz_numerator_cm:[a,b,c,d]})=>a<=hi*1e8&&c>=lo*1e8&&b<=600*1e8&&d>=400*1e8);
 const keys=new Set(rows.flatMap(p=>p.required_closed_terrain_chunks.map(x=>x.join())));
 for(const t of terrain.chunks)if(t.chunk[0]*100<hi&&(t.chunk[0]+1)*100>lo)keys.add(t.chunk.join());
 const patch=keys.has('-9,5');
 if(patch)for(const k of ['-10,5','-9,4','-8,5'])keys.add(k);
 const tiles=terrain.chunks.filter(t=>keys.has(t.chunk.join())).map(t=>Buffer.from(t.record_b64,'base64'));
 assert.equal(tiles.length,keys.size);
 const ps=await Promise.all(rows.map(async p=>{const b=await readFile(join(parcelDir,p.parcel_id+'.json'));assert.equal(sha(b),p.raw_sha256);return b;}));
 const layers=[];
 if(rows.some(p=>p.parcel_id===tower.parcel_id))layers.push(heavy);
 if(rows.some(p=>p.parcel_id===historic.parcel_id))layers.push(hen);
 if(patch)layers.push(cut,lower,upper);
 windows.set(w,{tiles,ps,layers,patch});
}
const u=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const i64=n=>{const b=Buffer.alloc(8);b.writeBigInt64LE(BigInt(n));return b;};
const b32=h=>Buffer.from(h,'hex');
const record=b=>[u(b.length),b];
function pkt(rev,w,h=1,a=1,entry=3,parts=windows.get(w)){
 return Buffer.concat([Buffer.from('AGW1'),b32(index.planning_context),b32(index.ensemble_content_sha256),b32(sha(ix)),
  u(rev),i64(w),u(entry),u(a),u(h),...record(manifest),u(parts.tiles.length),...parts.tiles.flatMap(record),
  u(parts.ps.length),...parts.ps.flatMap(record),...parts.layers.flatMap(record)]);
}
if(packetDir){
 await mkdir(packetDir,{recursive:true});
 for(const w of spans.keys())await writeFile(join(packetDir,'window'+w+'.bin'),pkt(1,w,1,1,w===-11?3:w===-10?1:4));
}
const wb=await readFile(wasm);
const {instance:{exports:e}}=await WebAssembly.instantiate(wb);
const f=k=>e['a07_unified_'+k];
const read=()=>Array.from({length:24},(_,i)=>f('read')(i));
const stable=()=>read().filter((_,i)=>i!==21&&i!==22);
function prep(b){const p=f('reserve')(b.length);assert(p>0);new Uint8Array(e.memory.buffer,p,b.length).set(b);return f('prepare')();}
const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
const reject=b=>assert.notEqual(prep(b),0);
const bad=pkt(1,-11);bad.write('AGD5');reject(bad);
reject(pkt(1,-11,1,1,4));
const W=windows.get(-11),M=windows.get(-10),E=windows.get(-9);
reject(pkt(1,-11,1,1,3,{...W,ps:W.ps.slice(1)}));
reject(pkt(1,-11,1,1,3,{...W,layers:W.layers.slice(0,-1)}));
const edit=Buffer.from(E.layers.at(-1));edit[40]^=1;
reject(pkt(1,-9,1,1,4,{...E,layers:[...E.layers.slice(0,-1),edit]}));
reject(pkt(1,-9,1,1,4,{...E,tiles:E.tiles.slice(1)}));
assert.equal(prep(pkt(1,-11)),0,'authentic historic initial combined window rejected');
assert.equal(f('commit')(1),0);assert.equal(read()[8],0);assert.notEqual(step(),0);assert.equal(f('seal')(1),0);
const start=read();
assert.equal(start[10],3258);assert.equal(start[18],253);
reject(pkt(2,-9,1,1,3)); // Nonoverlap cannot teleport the same player.
let traveled=0,section=0,swaps=[],seen=[],groundMax=0;
function switching(w,rev,roll){
 const a=stable();
 const h=a[14],hv=a[12];
 reject(pkt(rev,w,3-h,hv));
 reject(pkt(rev,w,h,3-hv));
 assert.equal(prep(pkt(rev,w,h,hv)),0,'actual same-pose closed window rejected '+JSON.stringify({w,rev,a}));
 assert.equal(f('validate')(rev),0);assert.equal(f('commit')(rev),0);assert.deepEqual(stable(),a);assert.notEqual(step(),0);
 if(roll){assert.equal(f('rollback')(rev),0);assert.deepEqual(stable(),a);reject(pkt(rev,w,h,hv));rev++;
   assert.equal(prep(pkt(rev,w,h,hv)),0);assert.equal(f('commit')(rev),0);assert.deepEqual(stable(),a);}
 assert.equal(f('seal')(rev),0);const b=stable();
 for(const i of [0,1,2,3,5,6,7,8,12,14,15,19])assert.equal(b[i],a[i],'physical or door reset across window '+i);
 assert.equal(b[9],w);assert(b[10]<=3600);
 swaps.push({old:a,next:b,rollback:roll});
}
function go(x,z,tol=.064,stream=false){
 for(let i=0;i<6000;i++){
  let p=read();
  if(stream===true&&p[9]===-11&&p[0]>=-990) switching(-10,3,true);
  if(stream===true&&p[9]===-10&&p[0]>=-905) switching(-9,5,true);
  if(stream==='return'&&p[9]===-9&&p[0]<=-905) switching(-10,9,false);
  if(stream==='return'&&p[9]===-10&&p[0]<=-990) switching(-11,10,false);
  p=read();
  const dx=x-p[0],dz=z-p[2],d=Math.hypot(dx,dz);
  if(d<=tol&&p[3]===1)return p;
  // A real descending body can be airborne at its horizontal target.
  // Continue actual gravity ticks without movement until it lands.
  assert.equal(d<=tol?step():step(.58*dx/d,.58*dz/d),0);
  const q=read(),hd=Math.hypot(q[0]-p[0],q[2]-p[2]),dy=Math.abs(q[1]-p[1]);
  assert(q[5]===p[5]+1&&q[6]===0&&q[7]===0&&hd<=.065&&dy<=.321,
    'same-controller route lost fixed movement '+JSON.stringify({p,q,x,z,section}));
  if(stream===true){traveled+=hd;groundMax=Math.max(groundMax,dy);}
 }
 throw Error('combined route input budget');
}
// Real HEN exterior actuator, not a debug mode or synthetic state write.
go(-991.20,512.49);const action=go(-991.20,513.41,.044);
assert.equal(action[21],1);
const prior=stable();
assert.equal(f('door_prepare')(2,1,2,2),0);
assert.notEqual(step(),0);assert.equal(f('commit')(2),0);assert.deepEqual(stable(),prior);
assert.equal(f('seal')(2),0);assert.equal(read()[14],2);assert.equal(read()[15],1);assert.equal(read()[19],2);
go(-991.20,512.49);
for(const [x,z] of way){const q=go(x,z,.064,true);seen.push(q.slice(0,12));section++;}
const approached=read();
assert.equal(approached[9],-9);assert.equal(approached[10],820);assert.equal(approached[14],2);
assert.equal(approached[15],1);assert.equal(approached[16],1);assert.equal(approached[17],94);assert.equal(approached[18],0);
assert.equal(f('door_prepare')(7,2,2,1),1,'detached historic door commanded without real source');
assert.equal(swaps.length,2);assert.equal(swaps[0].next[10],3500);assert.equal(swaps[1].next[10],820);
const lowerPathPoints=JSON.parse(lower).route_xzy_cm;
for(const [x,z] of lowerPathPoints)go(x/100,z/100);
const cellar=read();
assert(cellar[1]<766&&cellar[3]===1&&cellar[23]===2);
assert.equal(cellar[6],0);
const below=stable();
assert.equal(prep(pkt(7,-9,2)),0);assert.equal(f('commit')(7),0);assert.deepEqual(stable(),below);
assert.equal(f('rollback')(7),0);assert.deepEqual(stable(),below);
assert.equal(prep(pkt(8,-9,2)),0);assert.equal(f('commit')(8),0);assert.equal(f('seal')(8),0);
assert.equal(read()[14],2);assert.equal(read()[15],1);
for(const [x,z] of [...lowerPathPoints].reverse().slice(1))go(x/100,z/100);
const end=go(-875,512.5);
assert.equal(end[6],0);
for(const [x,z] of [...way].reverse().slice(1))go(x,z,.064,'return');
let returned=read();
assert.equal(returned[9],-11);assert.equal(returned[14],2);assert.equal(returned[15],1);assert.equal(returned[19],2);
assert.equal(returned[18],253);assert.equal(swaps.length,4);
go(-991.20,512.49);
let blocked=null,stationary=0;
for(let i=0;i<100;i++){
 const a=read();assert.equal(step(.58,0),0);const b=read();
 stationary=(Math.hypot(a[0]-b[0],a[2]-b[2])<.0007&&a[1]===b[1])?stationary+1:0;
 if(stationary===30){blocked=b;break;}
}
assert(blocked&&blocked[3]===1&&blocked[6]===0&&Math.abs(blocked[0]+990.9485)<.002,
   'historic sealed closed state did not remount physically');
console.log(JSON.stringify({status:'PASS',wasmSha256:sha(wb),routeRaw:sha(r),windowCounts:[start[10],swaps[0].next[10],approached[10]],
 start,action,swaps,seen,traveled,groundMax,approached,cellar,end,returned,blocked,
 scope:'one actual controller across bound west historic, original road and hillside physics; no paving render/browser performance'}));
