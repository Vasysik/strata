// Real AGD5 immutable fixed-state whole-window integration proof. All source records originate outside the checker.
import { mkdir, readFile,writeFile } from 'node:fs/promises';
import { strict as assert } from 'node:assert';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
const [wasmPath,terrainPath,indexPath,parcelDir,overlayPath,packetDir] = process.argv.slice(2);
if (!overlayPath) throw Error('usage: node test-dynamic-runtime.mjs WASM DEV-TERRAIN.json CLUSTER-INDEX.json PARCELS-DIR EXACT-APARTMENTS.json [OUT-PACKETS]');
const overlay=await readFile(overlayPath);
assert.equal(createHash('sha256').update(overlay).digest('hex'),'be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2');
const overlayJson=JSON.parse(overlay);
const tower='6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f';
const indexBytes=await readFile(indexPath);
assert.equal(createHash('sha256').update(indexBytes).digest('hex'),'188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3');
const index = JSON.parse(indexBytes);
const terrain = JSON.parse(await readFile(terrainPath,'utf8'));
const manifest = Buffer.from(terrain.manifest_b64,'base64');
const wasmBytes=await readFile(wasmPath);
let {instance:{exports:e}} = await WebAssembly.instantiate(wasmBytes);
const i32 = n => {const o=Buffer.alloc(4);o.writeUInt32LE(n);return o;};
const i64 = n => {const o=Buffer.alloc(8);o.writeBigInt64LE(BigInt(n));return o;};
const b32 = s => Buffer.from(s,'hex');
const blob = b => [i32(b.length),b];
const span=new Map([[-11,[-1100,-970]],[-10,[-1000,-880]],[-9,[-900,-700]]]);
const windows={};
for(const [west,[x0,x1]] of span){
  const needed=index.parcels.filter(({bounds_xz_numerator_cm:[a,b,c,d]})=>
    a<=x1*1e8&&c>=x0*1e8&&b<=600*1e8&&d>=400*1e8);
  const sourceKeys=new Set(needed.flatMap(p=>p.required_closed_terrain_chunks.map(x=>JSON.stringify(x))));
  const closed=terrain.chunks.filter(t=>(t.chunk[0]>=west&&t.chunk[0]<west+2)
    || sourceKeys.has(JSON.stringify(t.chunk))).map(t=>Buffer.from(t.record_b64,'base64'));
  const bytes=await Promise.all(needed.map(x=>readFile(join(parcelDir,x.parcel_id+'.json'))));
  assert.equal(closed.length,west===-11?4:5);
  assert(needed.length<37);
  windows[west]={closed,bytes,hasTower:needed.some(x=>x.parcel_id===tower),nominal:needed.reduce((n,x)=>n+x.solid_count,0)};
}
const packet = (rev, west, ts=windows[west].closed, ps=windows[west].bytes, entry=0, variant=1, ext=windows[west].hasTower?overlay:null) => Buffer.concat([
  Buffer.from('AGD5'),b32(index.planning_context),b32(index.ensemble_content_sha256),
  b32('188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3'),
  i32(rev),i64(west),i32(entry),i32(variant),...blob(manifest),i32(ts.length),...ts.flatMap(blob),i32(ps.length),...ps.flatMap(blob),...(ext===null?[]:blob(ext)),
]);
if(packetDir){
  await mkdir(packetDir,{recursive:true});
  await Promise.all([
    ['west-core.agd5',packet(1,-11)],['middle-core.agd5',packet(2,-10)],
    ['middle-heavy.agd5',packet(1,-10,undefined,undefined,1)],['east-civic.agd5',packet(1,-9,undefined,undefined,2)],
  ].map(([name,value])=>writeFile(join(packetDir,name),value)));
}
function prepare(p) {
  const ptr=e.a07_dynamic_reserve(p.length);
  assert(ptr>0);new Uint8Array(e.memory.buffer,ptr,p.length).set(p);
  return e.a07_dynamic_prepare();
}
const pose = () => Array.from({length:14},(_,i)=>e.a07_dynamic_read(i));
const west=windows[-11];
const badOverlay=Buffer.from(overlay);badOverlay[100]^=1;
assert.notEqual(prepare(packet(1,-11,undefined,undefined,0,1,badOverlay)),0,'tampered exact authored overlay accepted');
assert.notEqual(prepare(packet(1,-11,undefined,undefined,0,1,null)),0,'missing authored overlay accepted');
assert.notEqual(prepare(packet(1,-11,undefined,undefined,0,0)),0,'unknown state accepted');
assert.notEqual(prepare(packet(1,-9,undefined,undefined,2,1,overlay)),0,'overlay accepted without base tower');
const invalid=packet(1,-11);invalid[36]^=1;
assert.notEqual(prepare(invalid),0,'wrong cluster commitment accepted');
assert.notEqual(prepare(packet(1,-11,west.closed,west.bytes.slice(1))),0,'missing source parcel accepted');
assert.notEqual(prepare(packet(1,-11,west.closed,[west.bytes[1],...west.bytes.slice(1)])),0,'duplicate source accepted');
const bad=Buffer.from(west.bytes[0]);bad[75]^=1;
assert.notEqual(prepare(packet(1,-11,west.closed,[bad,...west.bytes.slice(1)])),0,'tampered source accepted');
assert.notEqual(prepare(packet(1,-11,[windows[-9].closed[0],...west.closed.slice(1)])),0,'wrong tile subset accepted');
assert.notEqual(prepare(packet(1,-9)),0,'spawn into distant window accepted');
assert.equal(prepare(packet(1,-11)),0,'exact west window rejected');
assert.equal(e.a07_dynamic_validate(1),0);
assert.equal(e.a07_dynamic_commit(1),0);
assert.equal(e.a07_dynamic_read(8),0,'unsealed initial stage leaked');
assert.equal(e.a07_dynamic_seal(1),0);
const first=pose();
assert.equal(first[8],1);
assert.equal(first[9],-11);
assert.equal(first[10],3132); assert.deepEqual(first.slice(12),[1,48]);
const bearing=[40,10], len=Math.hypot(...bearing);
const walk=n=>{
  for(let f=0;f<n;f++)
    assert.equal(e.a07_dynamic_advance(16666667n,bearing[0]/len,bearing[1]/len,0),0);
};
walk(280);
const inOverlap=pose();
assert(inOverlap[0]>-999.65&&inOverlap[0]<-970.35,'actual walk failed to enter certified overlap');
assert.equal(inOverlap[6],0);
assert.notEqual(prepare(packet(2,-9)),0,'non-overlapping replacement accepted');
const middle=windows[-10];
assert.notEqual(prepare(packet(2,-10,undefined,undefined,0,2)),0,'active fixed variant unexpectedly replaceable');
assert.equal(prepare(packet(2,-10,[...middle.closed].reverse(),[...middle.bytes].reverse())),0);
assert.equal(e.a07_dynamic_validate(2),0);
assert.equal(e.a07_dynamic_commit(2),0);
assert.deepEqual(pose(),inOverlap);
assert.equal(e.a07_dynamic_rollback(2),0);
assert.deepEqual(pose(),inOverlap);
assert.notEqual(prepare(packet(2,-10)),0,'rolled-back revision accepted');
assert.equal(prepare(packet(3,-10)),0);
assert.equal(e.a07_dynamic_commit(3),0);
assert.equal(e.a07_dynamic_seal(3),0);
const replaced=pose();
assert.deepEqual(replaced.slice(0,4),inOverlap.slice(0,4));
assert.deepEqual(replaced.slice(5,8),inOverlap.slice(5,8));
assert.equal(replaced[9],-10);
assert.equal(replaced[10],3516); assert.deepEqual(replaced.slice(12),[1,392]);
walk(180);
const after=pose();
assert(Math.hypot(replaced[0]-after[0],replaced[2]-after[2])>2,'new window cannot continue physical motion');
assert.equal(after[6],0);
assert.equal(after[7],0);

const core={status:'PASS',first,inOverlap,replaced,after,bounded:true,rejected:11,exactPose:true,rollback:true};
async function actualRoute(entry,west,parcel,expectedCount,{variant=1,apartment=false}={}){
  const source = JSON.parse(await readFile(join(parcelDir,parcel+'.json')));
  let path = (source.decision??source.validation).proposed_walk_waypoints_xz_numerator_y_cm;
  if(apartment){
    const unit=overlayJson.apartments.find(x=>x.apartment_id==='00A');
    const pts=(a,role)=>a.map(q=>[...q,role+'-landing']);
    const kitchen=pts(unit.room_waypoints['00A-kitchen'],'00A-kitchen');
    path=[...path.slice(0,path.findIndex(q=>q[3]==='ground-landing')+1),
      ...pts(unit.entry_waypoints,'00A-entry'),...kitchen,...[...kitchen].reverse().slice(1),
      ...pts(unit.room_waypoints['00A-washroom'],'00A-washroom')];
  }
  assert.equal(path.length,expectedCount);
  ({instance:{exports:e}} = await WebAssembly.instantiate(wasmBytes));
  assert.equal(prepare(packet(1,west,undefined,undefined,entry,variant)),0,`actual source entry ${entry} rejected`);
  assert.equal(e.a07_dynamic_commit(1),0);
  assert.equal(e.a07_dynamic_seal(1),0);
  const begin=pose(),visited=[];
  assert.deepEqual(begin.slice(12),west===-9?[0,0]:[variant,392]);
  let length=0,maxHorizontalTick=0,maxVerticalTick=0;
  let previous=begin;
  for(let j=0;j<path.length;j++){
    const [xn,zn,yc,role]=path[j];const target=[xn/1e8,yc/100,zn/1e8];
    let completed=false,stall=0;
    for(let k=0;k<1000;k++){
      const p=pose(),dx=target[0]-p[0],dz=target[2]-p[2],dist=Math.hypot(dx,dz);
      if(dist<=.075){
        const tol=role.endsWith('-hall')||role.endsWith('-landing')||role==='flight-exit' ? 0.045 : 0.33;
        if(Math.abs(p[1]-target[1])<=tol&&p[3]===1){visited.push([j,role,...p.slice(0,3),p[5]]);completed=true;}
        break;
      }
      assert.equal(e.a07_dynamic_advance(16666667n,.58*dx/dist,.58*dz/dist,0),0);
      const q=pose(),delta=Math.hypot(q[0]-p[0],q[2]-p[2]),dv=Math.abs(q[1]-p[1]);
      assert(q[6]===0&&q[7]===0&&delta<=.065&&dv<=.321,'motion envelope or recovery '+JSON.stringify({j,role,target,p,q}));
      length+=delta;maxHorizontalTick=Math.max(maxHorizontalTick,delta);maxVerticalTick=Math.max(maxVerticalTick,dv);
      previous=q;
      stall=delta<.0007?stall+1:0;
      if(stall>=30)break;
    }
    if(!completed&&apartment&&variant===2){
      const feet=pose(),leaf=overlayJson.portals.find(p=>p.name==='00A-entry').state_payloads.closed.raw_development_collision_solids[0];
      const contactX=Math.max(...leaf.corners_xz_numerator_cm.map(q=>q[0]))/1e8;
      assert.equal(j,13); assert.equal(role,'00A-entry-landing'); assert.equal(stall,30);
      assert.equal(feet[3],1); assert(Math.abs(feet[0]-contactX-.3001)<.0005);
      return {entry,west,begin,end:feet,visited,blocked:true,role,contactM:feet[0]-contactX,ticks:feet[5]};
    }
    assert(completed,'actual route blocker '+JSON.stringify({entry,j,role,feet:pose(),target,previous,completed:visited.length}));
  }
  return {entry,west,begin,end:pose(),length,maxHorizontalTick,maxVerticalTick,visited:visited.length, ...(apartment?{samples:visited}: {})};
}
const heavy=await actualRoute(1,-10,'6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f',158);
const civic=await actualRoute(2,-9,'4222fff6559427a60d6bcbad726c880cb27f2edbae7ef89abcd055ca4210a096',19);
const open=await actualRoute(1,-10,tower,22,{apartment:true});
const closed=await actualRoute(1,-10,tower,22,{apartment:true,variant:2});
assert.deepEqual(closed.visited,open.samples.slice(0,closed.visited.length));
assert.equal(closed.blocked,true);


async function dynamic(){
 ({instance:{exports:e}}=await WebAssembly.instantiate(wasmBytes));
 const shown=()=>Array.from({length:17},(_,i)=>e.a07_dynamic_read(i)); // physical/identity only; action eligibility intentionally busy during txn
 const can=()=>e.a07_dynamic_read(17);
 const toggle=(r,n,v)=>e.a07_dynamic_door_prepare(r,n,v);
 assert.equal(prepare(packet(1,-10,undefined,undefined,1,1)),0);
 assert.equal(e.a07_dynamic_commit(1),0);
 assert.equal(e.a07_dynamic_seal(1),0);
 assert.deepEqual(shown().slice(12),[1,392,0,1,1]);
 assert.equal(can(),2);
 assert.equal(toggle(2,1,2),2,'unreachable door intent accepted');
 assert.equal(e.a07_dynamic_door_error(),2);
 const towerRaw=JSON.parse(await readFile(join(parcelDir,tower+'.json')));
 const path=towerRaw.decision.proposed_walk_waypoints_xz_numerator_y_cm;
 const prefix=path.slice(0,path.findIndex(p=>p[3]==='ground-landing')+1);
 const unit=overlayJson.apartments.find(a=>a.apartment_id==='00A');
 const safe=[-964.18,766.37,462.28], target=[-965.452,766.37,462.28];
 const routePoint=p=>[p[0]/1e8,p[2]/100,p[1]/1e8];
 function go(q,{blocks=false}={}){
  let stopped=0;
  for(let i=0;i<1500;i++){
   const p=shown(),dx=q[0]-p[0],dz=q[2]-p[2],dist=Math.hypot(dx,dz);
   if(dist<=.052){
    assert(!blocks,'closed actual leaf passage accepted');
    assert(p[3]===1&&Math.abs(p[1]-q[1])<.35);return p;
   }
   assert.equal(e.a07_dynamic_advance(16666667n,.58*dx/dist,.58*dz/dist,0),0);
   const a=shown(),l=Math.hypot(a[0]-p[0],a[2]-p[2]);
   assert(a[5]===p[5]+1&&a[6]===0&&a[7]===0&&l<=.065&&Math.abs(a[1]-p[1])<=.321);
   stopped=l<.0007?stopped+1:0;
   if(stopped===30){
    assert(blocks,'open physical route blocked '+JSON.stringify({a,q}));return a;
   }
  }throw Error('exact route time bound reached');
 }
 for(const w of [...prefix,...unit.entry_waypoints.slice(0,2)])go(routePoint(w));
 const upfront=go(safe);
 assert.equal(can(),1);
 assert.equal(toggle(2,1,1),5,'same state accepted');
 assert.equal(toggle(2,1,2),0);
 assert.equal(can(),0);assert.deepEqual(shown(),upfront);
 assert.notEqual(e.a07_dynamic_advance(16666667n,.58,0,0),0,'movement during accepted sweep');
 assert.equal(e.a07_dynamic_validate(2),0);
 assert.equal(e.a07_dynamic_commit(2),0);
 assert.deepEqual(shown(),upfront);
 assert.equal(e.a07_dynamic_rollback(2),0);
 assert.deepEqual(shown(),upfront);
 assert.equal(toggle(3,1,2),4,'nonce replay after rollback accepted');
 assert.notEqual(prepare(packet(3,-10,undefined,undefined,1,2)),0,'packet bypassed door transaction');
 const flip=(r,n,v)=>{
  const p=shown();
  assert.equal(toggle(r,n,v),0);assert.deepEqual(shown(),p);
  assert.equal(e.a07_dynamic_validate(r),0);assert.equal(e.a07_dynamic_commit(r),0);
  assert.deepEqual(shown(),p);assert.notEqual(e.a07_dynamic_advance(16666667n,0,0,0),0);
  assert.equal(e.a07_dynamic_seal(r),0);
  const q=shown();assert.deepEqual(q.slice(0,4),p.slice(0,4));assert.deepEqual(q.slice(5,12),p.slice(5,12));
  assert.deepEqual(q.slice(12),[v,392,n,1,v]);return q;
 };
 const closed=flip(3,2,2);
 const stopped=go(target,{blocks:true});
 assert(Math.abs(stopped[0]+964.6119)<.0005,'not actual closed leaf contact');
 assert.equal(can(),3);
 assert.equal(toggle(4,3,1),3,'conservative actor envelope occupancy ignored');
 go(safe);assert.equal(can(),1);
 const opened=flip(4,3,1);
 const crossed=go(target);
 assert(crossed[0]<-965.35&&crossed[6]===0);
 assert.equal(can(),3);
 assert.equal(toggle(5,4,2),3,'closing on player admitted');
 for(const p of unit.room_waypoints['00A-kitchen'].slice(1))go(routePoint(p));
 const kitchen=shown();
 const kitchenWitness=routePoint(unit.room_waypoints['00A-kitchen'].at(-1));
 const roomLeaf=overlayJson.portals.find(p=>p.name==='00A-kitchen').state_payloads.closed.raw_development_collision_solids[0];
 const otherSide=Math.min(...roomLeaf.corners_xz_numerator_cm.map(p=>p[0]))/1e8;
 assert(Math.hypot(kitchen[0]-kitchenWitness[0],kitchen[2]-kitchenWitness[2])<=.052,
   'authored kitchen landmark not visited');
 assert(kitchen[0]<otherSide-.3&&kitchen[3]===1&&Math.abs(kitchen[1]-kitchenWitness[1])<=.045,
   'body did not entirely cross original kitchen portal and stand on actual support');
 return {status:'PASS',upfront,closed,stopped,opened,crossed,kitchen,
    distanceToClosedLeafM:stopped[0]+964.912,physicalCloseAndOpen:true,rollback:true,nearBypassRejected:true};
}
const controlled=await dynamic();
console.log(JSON.stringify({status:'PASS',core,heavy,civic,interior:{open,closed},dynamic:controlled},null,2));
