
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [root,prior,overlays,wasm,pondPath,fixturePath,packetDir]=process.argv.slice(2);
if(!fixturePath)throw Error('usage: node test-mixed-west-pond.mjs AGW2_PLAYER AGW1_PLAYER OVERLAY_DIR AGP1_WASM WPD1_RAW FIXTURE [PACKET-DIR]');
const {openWestUnified,unifiedPacket}=await import(pathToFileURL(join(resolve(root),'west-source-v2.mjs')));
const file=async u=>{const path=new URL(u).pathname,n=path.split('/').at(-1);
 const location=n.startsWith('agw2-house-')?join(overlays,n.slice(11,15)+'-expected.json'):
 join(n==='agc3-ensemble-receipt.json'?root:prior,path.slice(1));
 return new Response(await readFile(location));};
const source=await openWestUnified({url:new URL('http://127.0.0.1/'),fetchAsset:file});
const sha=b=>createHash('sha256').update(b).digest('hex');
const wb=await readFile(wasm);
const pall=await readFile(pondPath);
assert.equal(sha(pall),'e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03');
const fixtureBytes=await readFile(fixturePath);
assert.equal(sha(fixtureBytes),'0a6c17d6c11f798e64e679905788f60664dc1db691cea8fcd518f0e1cc3803c7');
const fixture=JSON.parse(fixtureBytes);
assert.equal(fixture.pond_content_sha256,JSON.parse(pall).content_sha256);
const {instance:{exports:e}}=await WebAssembly.instantiate(wb);
const windows=new Map();
for(const w of [-12,-11,-10,-9])windows.set(w,await source.window(w));
const trace=[],blobs=new Map();
const f=k=>(...args)=>{
 const result=e['a07_pond_handoff_'+k](...args);
 if(packetDir&&!['read','reserve','prepare'].includes(k))trace.push([k,args.map(x=>typeof x==='bigint'?Number(x):x),result]);
 return result;
};
const read=()=>Array.from({length:28},(_,i)=>f('read')(i)),stable=()=>read().map((v,i)=>i===21||i===22?null:v);
const pond=JSON.parse(pall);
const u32=i=>{const b=Buffer.alloc(4);b.writeUInt32LE(i);return b;};
const record=b=>Buffer.concat([u32(b.length),b]);
const wire=(r,w,h=1,a=1,body=pall,choice=windows.get(w===-8?-10:w))=>{
 const packet=Buffer.from(unifiedPacket(choice,r,{heavy:h,historic:a},1));
 packet.write('AGP1');packet.writeBigInt64LE(BigInt(w),104);
 return w===-8?Buffer.concat([packet,record(body)]):packet;
};
const pkt=wire;
function prep(b){
 const p=f('reserve')(b.length);assert(p>0);new Uint8Array(e.memory.buffer,p,b.length).set(b);
 const code=f('prepare')();if(packetDir){const digest=sha(b);blobs.set(digest,b);trace.push(['prepare',[digest],code]);}
 return code;
}
const reject=b=>assert.notEqual(prep(b),0);
const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
const spans=new Map([[-12,[-1100,-1000]],[-11,[-1020,-970]],[-10,[-980,-900]],[-9,[-910,-700]]]);
let rev=1,frame='tower outdoor street',traveled=0,maxY=0,swaps=[],pondSeams=[],pondRise=0,maxGroundResidual=0;
reject(pkt(1,-8)); // Never a second boot/spawn in the extension.
assert.equal(prep(pkt(1,-10)),0);assert.equal(f('commit')(1),0);assert.equal(f('seal')(1),0);
const start=read();
reject(pkt(2,-8)); // Matching tiles alone do not authorize transfer from the tower.
function switching(w,roll){
 const a=stable();const h=a[14],hv=a[12];rev++;
 reject(pkt(rev,w,hv,3-h));reject(pkt(rev,w,3-hv,h));
 assert.equal(prep(pkt(rev,w,hv,h)),0,'actual exact overlap rejected '+JSON.stringify({w,rev,a}));
 assert.equal(f('validate')(rev),0);assert.equal(f('commit')(rev),0);assert.deepEqual(stable(),a);assert.notEqual(step(),0);
 if(roll){assert.equal(f('rollback')(rev),0);assert.deepEqual(stable(),a);reject(pkt(rev,w,hv,h));rev++;
  assert.equal(prep(pkt(rev,w,hv,h)),0);assert.equal(f('commit')(rev),0);assert.deepEqual(stable(),a);}
 assert.equal(f('seal')(rev),0);const b=stable();
 for(const i of [0,1,2,3,5,6,7,8,12,14,15,19,23])assert.equal(b[i],a[i],'physical or door reset across window '+i);
 assert.equal(b[9],w);assert(b[10]<=3600);
 assert.deepEqual(b.slice(26),w===-8?[8,21]:[0,0]);

 if(packetDir)trace.push(['pose',[],read()]);
 swaps.push({from:a[9],to:w,x:b[0],z:b[2],count:b[10],b481:b[24],h736:b[25],tick:b[5],rollback:roll});
}
const g=new Map(pond.mixed_chunks.map(q=>[q.chunk_xz.join(),q.surface_y_cm_row_major]));
for(const t of windows.get(-10).tiles){
 const b=Buffer.from(t.bytes);g.set(t.key,Array.from({length:121},(_,i)=>Number(b.readBigInt64LE(87+8*i))));
}
function natural(x,z){
 const a=Math.floor(x/100),b=Math.floor(z/100),h=g.get([a,b].join());assert(h);
 const gx=(x-a*100)/10,gz=(z-b*100)/10,ix=Math.min(9,Math.floor(gx)),iz=Math.min(9,Math.floor(gz)),u=gx-ix,v=gz-iz,k=iz*11+ix;
 const [A,B,C,D]=[k,k+1,k+11,k+12].map(i=>h[i]/100);
 return u+v<=1?A+(B-A)*u+(C-A)*v:D+(B-D)*(1-v)+(C-D)*(1-u);
}
function go(x,z,tol=.062){
 for(let i=0;i<6000;i++){
  const p=read(),dx=x-p[0],dz=z-p[2],d=Math.hypot(dx,dz);
  if(d<=tol&&p[3]===1)return p;
  assert.equal(d<=tol?step():step(.58*dx/d,.58*dz/d),0);
  const q=read(),hd=Math.hypot(q[0]-p[0],q[2]-p[2]),dy=Math.abs(q[1]-p[1]);

  assert(q[5]===p[5]+1&&q[6]===0&&q[7]===0&&hd<=.065&&dy<=.321,
    'same-controller route lost fixed movement '+JSON.stringify({p,q,x,z,frame}));
  if(packetDir&&q[5]%120===0)trace.push(['pose',[],q]);
  if(q[9]===-8){
   const residual=Math.abs(q[1]-natural(q[0],q[2]));
   assert(q[3]===1&&[1,3].includes(q[23])&&residual<.12);
   pondRise=Math.max(pondRise,dy);maxGroundResidual=Math.max(maxGroundResidual,residual);
   if((p[2]>=400)!==(q[2]>=400))pondSeams.push({previous:p.slice(0,3),next:q.slice(0,3),tick:q[5],dy});
  }
  traveled+=hd;maxY=Math.max(maxY,dy);
 }
 throw Error('combined route input budget '+JSON.stringify({x,z,frame,read:read()}));
}

// Set an actual nonzero latching state before any district movement. Thus
// default booleans or a substituted WPD1 body cannot accidentally pass.
const parcelDir=join(prior,'successor-input/agc3');
const base=JSON.parse(await readFile(join(parcelDir,'6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f.json')));
const towerRoute=base.decision.proposed_walk_waypoints_xz_numerator_y_cm;
const stair=towerRoute.slice(0,towerRoute.findIndex(p=>p[3]==='ground-landing')+1);
for(const [x,z] of stair)go(x/1e8,z/1e8);
go(-962.5,462.28);const stance=go(-964.16,462.28,.035);assert.equal(stance[22],1);
rev++;assert.equal(f('door_prepare')(rev,1,1,2),0);assert.equal(f('commit')(rev),0);assert.equal(f('seal')(rev),0);
assert.deepEqual([read()[12],read()[14],read()[15],read()[19]],[2,1,1,1]);
go(-962.5,462.28);
for(const [x,z] of [...stair].reverse())go(x/1e8,z/1e8);
const planned=fixture.actual_proof_commands_from_tower_cm.map(([x,z,w])=>[x/100,z/100,w]);
go(-962.5,450);const street=read();traveled=0;
for(const [x,z,next] of planned){
 frame='pond approach '+x+' '+z;const p=go(x,z,.027);
 assert.equal(p[23],1,'not original ground '+frame);
 if(next)switching(next,true);
}
const dry=read();
assert(dry[0]>=-924.69&&dry[0]<=-900.35&&dry[2]>=400.35&&dry[2]<=400.49);
assert(Math.abs(dry[1]-762.16601)<.0002);
const dryOutboundMetres=traveled;
const bad=Buffer.from(pall);bad[321]^=1;
reject(pkt(rev+1,-8,2,1,bad));
reject(pkt(rev+1,-8,2,1,Buffer.alloc(0)));
reject(Buffer.concat([pkt(rev+1,-8,2,1),Buffer.from([0])]));
const canonical=o=>Array.isArray(o)?'['+o.map(canonical).join(',')+']':o!==null&&typeof o==='object'?
 '{'+Object.keys(o).sort().map(k=>JSON.stringify(k)+':'+canonical(o[k])).join(',')+'}':JSON.stringify(o);
const rehash=(obj,domain)=>{
 const tmp={...obj};delete tmp.content_sha256;
 obj.content_sha256=sha(Buffer.concat([Buffer.from(domain),Buffer.from(canonical(tmp))]));
};
const tamper=structuredClone(pond),block=tamper.mixed_chunks[0];
block.original_coarse_wet_height_water_flood_kind_flags[0][4]^=1;
rehash(block,'STRATA/A03/west-pond-access-dev1\0chunk\0');rehash(tamper,'STRATA/A03/west-pond-access-dev1\0');
reject(pkt(rev+1,-8,2,1,Buffer.from(canonical(tamper))));
const c=windows.get(-10);
const incorrect=pkt(rev+1,-8,2,1);
// After 124-byte header, manifest length+raw at 124..287 then tile count at 288.
incorrect.writeUInt32LE(2,288);reject(incorrect);
for(const key of ['-10,4','-9,4']){
 const q=pkt(rev+1,-8,2,1),i=c.tiles.findIndex(t=>t.key===key);
 assert(i>=0);q[292+i*1061+111]^=1;reject(q);
}
const missingDrySlots=new Set(c.tiles.map(t=>t.key));assert(missingDrySlots.has('-10,4')&&missingDrySlots.has('-9,4'));
switching(-8,true);const mixedActive=read();assert.deepEqual(mixedActive.slice(26),[8,21]);
assert.deepEqual([mixedActive[12],mixedActive[14],mixedActive[15],mixedActive[19]],[2,1,1,1]);
frame='exact mixed connector and dry water viewpoint';
const pondDistance0=traveled;
go(-924.63,400.15,.027);go(-900.38,400.15,.027);go(-900.38,399.6,.027);
go(-900,398.7,.027);const midway=go(-900,370,.027);assert.equal(midway[23],3);
reject(pkt(rev+1,-10,2,1));reject(pkt(rev+1,-9,2,1));
switching(-8,true); // Actual rollback while supported by mixed material, no aquatic collider.
const bank=go(-900,315.35,.027);
const pondOutwardMetres=traveled-pondDistance0;
assert(pondOutwardMetres>108&&pondOutwardMetres<112&&bank[23]===3&&bank[2]-45150/149>12);
let stopped=null;
for(let i=0;i<20;i++){
 const p=read();assert.equal(step(0,-.58),0);const q=read();
 if(q[7]===1){assert.deepEqual(q.slice(0,7),p.slice(0,7));stopped=q;break;}
}
assert(stopped,'unsafe further movement toward water did not fail closed');
for(let i=0;i<60;i++){assert.equal(step(0,-.58),0);assert.deepEqual(read(),stopped);}
frame='back over the same mixed source seam';
go(-900,398.7,.026);go(-900.38,399.6,.026);go(-900.38,400.15,.026);
go(-924.63,400.15,.026);const backDry=go(-924.63,400.38,.026);assert.equal(backDry[23],1);
switching(-10,true);const dismounted=read();
assert.deepEqual(dismounted.slice(26),[0,0]);assert.equal(dismounted[12],2);assert.equal(dismounted[15],1);
const reversed=fixture.actual_proof_commands_return_cm.map(([x,z,w])=>[x/100,z/100,w]);
for(const [x,z,next] of reversed){
 frame='return from shared dry-side overlap '+x+' '+z;const p=go(x,z,.027);
 assert.equal(p[23],1,'not original ground '+frame);
 if(next)switching(next,true);
}
const returned=read();assert(returned[9]===-10&&returned[6]===0&&returned[15]===1);
assert.equal(swaps.length,15);assert(traveled>894&&traveled<902);
assert.equal(pondSeams.length,2);assert(pondRise<.01&&pondSeams.every(s=>s.dy<.004));
assert.deepEqual(Object.fromEntries([...windows].map(([k,v])=>[k,v.tiles.map(t=>t.key)])),fixture.c1_windows);
if(packetDir){
 await mkdir(packetDir,{recursive:true});trace.push(['pose',[],returned]);
 for(const [digest,b] of blobs)await writeFile(join(packetDir,digest+'.bin'),b);
 await writeFile(join(packetDir,'controller-tape.ndjson'),trace.map(row=>JSON.stringify(row)).join('\n')+'\n');
}
console.log(JSON.stringify({status:'PASS',wasmSha:sha(wb),fixtureSha:sha(fixtureBytes),start,stance,street,dry,mixedActive,midway,bank,stopped,dismounted,returned,swaps,
 dryOutboundMetres,pondOutwardMetres,roundtrip:traveled,maxY,pondSeams,pondRise,maxGroundResidual,tileClosure:Object.fromEntries([...windows].map(([k,v])=>[k,v.tiles.map(t=>t.key)])),
 scope:'same controller without second spawn; exact original mixed natural route, water faces render-only, certified approach stop before shore; no browser'}));
