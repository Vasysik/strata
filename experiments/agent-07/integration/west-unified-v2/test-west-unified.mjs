import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
const [wasm,carrier,indexPath,parcelDir,heavyPath,henPath,cutPath,lowerPath,upperPath,routePath,b481Path,h736Path,connectorPath,packetDir]=process.argv.slice(2);
if(!connectorPath)throw Error('usage: node test-west-unified.mjs WASM CARRIER INDEX PARCELS HEAVY HEN CUT LOWER UPPER ORIGINAL_ROUTE B481 H736 CONNECTOR [PACKETS]');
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
const connectorBytes=await readFile(connectorPath);
assert.equal(sha(connectorBytes),'deb92bef0c3562886fd14aba21af3453e0f1e7ab6de2b16a5671fc82ea593225');
const connector=JSON.parse(connectorBytes);
const [b481,h736]=await Promise.all([b481Path,h736Path].map(p=>readFile(p)));
assert.equal(sha(b481),'6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402');
assert.equal(sha(h736),'9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89');
const fixed=[b481,h736].map(b=>[JSON.parse(b),b]);
const bounds=new Map([['b481',[-104351320000,50456000000,-103425680000,52043000000]],['736c',[-96495640000,55456000000,-95423360000,57043000000]]]);
const historic=JSON.parse(hen),tower=JSON.parse(heavy);
const spans=new Map([[-12,[-1100,-1000]],[-11,[-1020,-970]],[-10,[-980,-900]],[-9,[-910,-700]]]);
const windows=new Map();
for(const [w,[lo,hi]] of spans){
 const rows=index.parcels.filter(p=>{const [a,b,c,d]=bounds.get(p.parcel_id.slice(0,4))??p.bounds_xz_numerator_cm;return a<=hi*1e8&&c>=lo*1e8&&b<=600*1e8&&d>=400*1e8;});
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
 for(const [h,b] of fixed)if(rows.some(p=>p.parcel_id===h.parcel_id))layers.push(b);
 if(patch)layers.push(cut,lower,upper);
 windows.set(w,{tiles,ps,layers,patch});
}
const u=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b;};
const i64=n=>{const b=Buffer.alloc(8);b.writeBigInt64LE(BigInt(n));return b;};
const b32=h=>Buffer.from(h,'hex');
const record=b=>[u(b.length),b];
function pkt(rev,w,h=1,a=1,entry=3,parts=windows.get(w)){
 return Buffer.concat([Buffer.from('AGW2'),b32(index.planning_context),b32(index.ensemble_content_sha256),b32(sha(ix)),
  u(rev),i64(w),u(entry),u(a),u(h),...record(manifest),u(parts.tiles.length),...parts.tiles.flatMap(record),
  u(parts.ps.length),...parts.ps.flatMap(record),...parts.layers.flatMap(record)]);
}
if(packetDir){
 await mkdir(packetDir,{recursive:true});
 for(const w of spans.keys())await writeFile(join(packetDir,'window'+w+'.bin'),pkt(1,w,1,1,w===-12?0:w===-11?3:w===-10?1:4));
}
const wb=await readFile(wasm);
let {instance:{exports:e}}=await WebAssembly.instantiate(wb);
const trace=[], blobs=new Map();
const f=k=>(...args)=>{
 const result=e['a07_unified2_'+k](...args);
 if(packetDir&&!['read','reserve','prepare'].includes(k))trace.push([k,args.map(x=>typeof x==='bigint'?Number(x):x),result]);
 return result;
};
const read=()=>Array.from({length:26},(_,i)=>f('read')(i));
const stable=()=>read().map((v,i)=>i===21||i===22?null:v);
function prep(b){
 const p=f('reserve')(b.length);assert(p>0);new Uint8Array(e.memory.buffer,p,b.length).set(b);
 const result=f('prepare')();if(packetDir){
  const digest=sha(b);blobs.set(digest,b);trace.push(['prepare',[digest],result]);
 }return result;
}
const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
const reject=b=>assert.notEqual(prep(b),0);
const M=windows.get(-11),W=windows.get(-12),C=windows.get(-10),E=windows.get(-9);
const old=pkt(1,-11);old.write('AGW1');reject(old);
reject(pkt(1,-11,1,1,4));
reject(pkt(1,-11,1,1,3,{...M,ps:M.ps.slice(1)}));
reject(pkt(1,-11,1,1,3,{...M,layers:M.layers.slice(0,-1)}));
reject(pkt(1,-9,1,1,4,{...E,tiles:E.tiles.slice(1)}));
const edit=Buffer.from(W.layers.at(-1));edit[40]^=1;
reject(pkt(1,-12,1,1,0,{...W,layers:[...W.layers.slice(0,-1),edit]}));
reject(pkt(1,-10,1,1,1,{...C,layers:C.layers.slice(0,-1)}));
let rev=1;
assert.equal(prep(pkt(rev,-11)),0,'authentic historic initial combined window');
assert.equal(f('commit')(rev),0);assert.equal(read()[8],0);assert.notEqual(step(),0);assert.equal(f('seal')(rev),0);
const start=read();
assert.equal(start[18],253);assert.equal(start[24]+start[25],0);
reject(pkt(2,-9,1,1,3));
let traveled=0,swaps=[],visits=[],frame='approach',maxY=0;
function switching(w,roll){
 const a=stable();const h=a[14],hv=a[12];rev++;
 reject(pkt(rev,w,3-h,hv));reject(pkt(rev,w,h,3-hv));
 assert.equal(prep(pkt(rev,w,h,hv)),0,'actual exact overlap rejected '+JSON.stringify({w,rev,a}));
 assert.equal(f('validate')(rev),0);assert.equal(f('commit')(rev),0);assert.deepEqual(stable(),a);assert.notEqual(step(),0);
 if(roll){assert.equal(f('rollback')(rev),0);assert.deepEqual(stable(),a);reject(pkt(rev,w,h,hv));rev++;
  assert.equal(prep(pkt(rev,w,h,hv)),0);assert.equal(f('commit')(rev),0);assert.deepEqual(stable(),a);}
 assert.equal(f('seal')(rev),0);const b=stable();
 for(const i of [0,1,2,3,5,6,7,8,12,14,15,19,23])assert.equal(b[i],a[i],'physical or door reset across window '+i);
 assert.equal(b[9],w);assert(b[10]<=3600);
 if(packetDir)trace.push(['pose',[],read()]);
 swaps.push({from:a[9],to:w,x:b[0],z:b[2],count:b[10],b481:b[24],h736:b[25],tick:b[5],rollback:roll});
}
function go(x,z,tol=.062){
 for(let i=0;i<6000;i++){
  const p=read(),dx=x-p[0],dz=z-p[2],d=Math.hypot(dx,dz);
  if(d<=tol&&p[3]===1)return p;
  assert.equal(d<=tol?step():step(.58*dx/d,.58*dz/d),0);
  const q=read(),hd=Math.hypot(q[0]-p[0],q[2]-p[2]),dy=Math.abs(q[1]-p[1]);
  if(packetDir&&q[5]%120===0)trace.push(['pose',[],q]);
  assert(q[5]===p[5]+1&&q[6]===0&&q[7]===0&&hd<=.065&&dy<=.321,
    'same-controller route lost fixed movement '+JSON.stringify({p,q,x,z,frame}));
  traveled+=hd;maxY=Math.max(maxY,dy);
 }
 throw Error('combined route input budget '+JSON.stringify({x,z,frame,read:read()}));
}
const wd=(x,z)=>go(x/100,z/100);
const walk=pts=>pts.map(([x,z])=>wd(x,z)).at(-1);
const path=h=>[...h.street_route,...h.stair_paths[0].slice(1),...h.apartment_routes[1]['01-kitchen'].slice(1)];
function house(h){
 const rows=path(h);
 for(const [x,z,y,role] of rows){
  frame=h.parcel_id.slice(0,4)+' '+role;
  const q=go(x/1e8,z/1e8);
  assert(Math.abs(q[1]-y/100)<.34,JSON.stringify({frame,q,want:y/100}));
 }
 const aboard=read();
 assert(aboard[23]===2&&aboard[3]===1);
 assert(Math.abs(aboard[1]-rows.at(-1)[2]/100)<.045);
 visits.push({home:h.parcel_id.slice(0,4),feet:aboard.slice(0,3),tick:aboard[5],checks:rows.length});
 for(const [x,z,,role] of [...rows].reverse().slice(1)){frame='return '+h.parcel_id.slice(0,4)+' '+role;go(x/1e8,z/1e8);}
}
go(-991.20,512.49);const action=go(-991.20,513.41,.044);assert.equal(action[21],1);
const prior=stable();rev++;assert.equal(f('door_prepare')(rev,1,2,2),0);
assert.notEqual(step(),0);assert.equal(f('commit')(rev),0);assert.deepEqual(stable(),prior);
assert.equal(f('seal')(rev),0);assert.equal(read()[14],2);assert.equal(read()[15],1);
go(-991.20,512.49);
const asHeight=v=>{const [n,d='1']=v.toString().split('/');return Number(n)/Number(d)/100;};
function connectorLeg(leg){
 const {from,to,exact_c1_ground_waypoints_xzy_cm:points}=connector.authored_fragments_in_visit_order[leg];
 frame=from+' to '+to+' on authored road';
 const transfers=connector.candidate_handoff_poses.filter(p=>p.stage===leg);
 const band=i=>i-12;
 for(let j=0;j<points.length;j++){
  const [x,z,y]=points[j];
  if(j>0){
   const [x0,z0]=points[j-1], dx=x-x0, dz=z-z0;
   const on=({pose_xzy_cm:[a,b]})=>
    dx*(b-z0)-dz*(a-x0)===0&&((a-x0)*dx+(b-z0)*dz)>0&&((a-x0)*dx+(b-z0)*dz)<=dx*dx+dz*dz;
   for(const {pose_xzy_cm:[a,b,h],band_from_to:[old,next]} of transfers.filter(on).sort((p,q)=>
    (p.pose_xzy_cm[0]-q.pose_xzy_cm[0])*dx+(p.pose_xzy_cm[1]-q.pose_xzy_cm[1])*dz)){
    const q=wd(a,b);assert.equal(q[9],band(old));assert.equal(q[23],1);
    assert(Math.abs(q[1]-asHeight(h))<.04);
    switching(band(next),[0,1,3].includes(next));
   }
  }
  const q=wd(x,z);
  assert.equal(q[23],1,JSON.stringify({to,q,x,z}));
  assert(Math.abs(q[1]-asHeight(y))<.045,JSON.stringify({to,q,x,z,y}));
 }
}
connectorLeg(0);assert.equal(read()[24],457);house(fixed[0][0]);
connectorLeg(1);assert.equal(read()[25],480);house(fixed[1][0]);
connectorLeg(2);
assert.equal(read()[17],94);assert.equal(read()[16],1);
assert.equal(read()[14],2);assert.equal(read()[15],1);assert.equal(read()[19],2);
assert.equal(f('door_prepare')(rev+1,2,2,1),1,'detached historic door commanded without real source');
const ground=read();
for(const [x,z] of JSON.parse(lower).route_xzy_cm){frame='actual retained HCL descent';wd(x,z);}
const cellar=read();assert(cellar[1]<766&&cellar[3]===1&&cellar[23]===2&&cellar[6]===0);
for(const [x,z] of [...JSON.parse(lower).route_xzy_cm].reverse().slice(1)){frame='actual retained HCL ascent';wd(x,z);}
frame='HCL to retained historic road';
for(const [x,z] of [...way].reverse().slice(1)){
 if(x<=-905&&z===599&&read()[9]===-9){go(-905,z);switching(-10,false);}
 if(x<=-975&&z===599&&read()[9]===-10){go(-975,z);switching(-11,false);}
 go(x,z);
}
const returned=read();
assert.equal(returned[9],-11);assert.equal(returned[18],253);assert.equal(returned[14],2);assert.equal(returned[15],1);
go(-991.20,512.49);
let blocked=null,stationary=0;
for(let i=0;i<100;i++){
 const a=read();assert.equal(step(.58,0),0);const b=read();
 stationary=(Math.hypot(a[0]-b[0],a[2]-b[2])<.0007&&a[1]===b[1])?stationary+1:0;
 if(stationary===30){blocked=b;break;}
}
assert(blocked&&blocked[3]===1&&blocked[6]===0&&Math.abs(blocked[0]+990.9485)<.002,
 'sealed 08da closed state did not remount physically');
const continuousEnd=read(),continuousDistance=traveled;
if(packetDir)trace.push(['pose',[],continuousEnd],['reset',[],0]);
// Independently regress the preserved original 00A actor and interactive leaf within band C.
({instance:{exports:e}}=await WebAssembly.instantiate(wb));
frame='preserved tower 00A supplied 4-window port';
assert.equal(prep(pkt(1,-10,1,1,1)),0);
assert.equal(f('commit')(1),0);assert.equal(f('seal')(1),0);
const host=JSON.parse(await readFile(join(parcelDir,tower.parcel_id+'.json')));
for(const [x,z,y,role] of host.decision.proposed_walk_waypoints_xz_numerator_y_cm){
 go(x/1e8,z/1e8);
 if(role==='ground-landing')break;
}
go(-962.5,462.28);const towerStance=go(-964.16,462.28,.035);
assert.equal(towerStance[22],1);
assert.equal(f('door_prepare')(2,1,1,2),0);
assert.equal(f('commit')(2),0);assert.equal(f('seal')(2),0);
stationary=0;let latch=null;
for(let i=0;i<100;i++){const a=read();assert.equal(step(-.58,0),0);const b=read();
 stationary=(Math.hypot(a[0]-b[0],a[2]-b[2])<.0007&&a[1]===b[1])?stationary+1:0;
 if(stationary===30){latch=b;break;}
}
assert(latch&&latch[3]===1&&latch[6]===0&&Math.abs(latch[0]+964.6119)<.004);
go(-964.16,462.28,.035);
assert.equal(f('door_prepare')(3,2,1,1),0);assert.equal(f('commit')(3),0);assert.equal(f('seal')(3),0);
go(-965.452,462.28);go(-965.452,469.855);const kitchen=go(-970,469.855);
assert(kitchen[6]===0&&kitchen[23]===2&&Math.abs(kitchen[1]-766.3701)<.001&&kitchen[12]===1&&kitchen[15]===2);
if(packetDir){
 trace.push(['pose',[],kitchen]);
 for(const [digest,b] of blobs)await writeFile(join(packetDir,digest+'.bin'),b);
 await writeFile(join(packetDir,'controller-tape.ndjson'),trace.map(row=>JSON.stringify(row)).join('\n')+'\n');
}
console.log(JSON.stringify({status:'PASS',source:sha(wb),start,visits,swaps,ground,cellar,returned,historicClosed:blocked,continuousEnd,
 continuousDistance,maxY,towerStance,towerClosed:latch,towerKitchen:kitchen,
 scope:'Exact same actor: HEN3 dynamic, two fixed west houses, original road, HCL1 cut and return; preserved independent 00A physical control; no renderer/browser claim'}));
