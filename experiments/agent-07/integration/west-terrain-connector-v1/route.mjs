import fs from 'node:fs';import path from 'node:path';import {createHash} from 'node:crypto';import assert from 'node:assert/strict';
const [wasm,P,R]=process.argv.slice(2);if(!R)throw Error('usage: node route.mjs BUILT-WASM EXTRACTED-SOURCE OUTPUT');
const bin=n=>fs.readFileSync(n),sh=b=>createHash('sha256').update(b).digest('hex');
const E=(await WebAssembly.instantiate(bin(wasm))).instance.exports;
const S=(k,...ar)=>E['a07_pond_handoff_'+k](...ar),r=(i)=>S('read',i), info=()=>Array.from({length:30},(_,k)=>r(k)), tape=[],inputs=new Map;
const state=()=>{const p=info();tape.push(['pose',[],p.slice(0,28)]);return p;};
const call=(k,...args)=>{let rc=S(k,...args);tape.push([k,args.map(n=>typeof n==='bigint'?Number(n):n),rc]);return rc};
function prep(b){const sha=sh(b);inputs.set(sha,b);const p=S('reserve',b.length);new Uint8Array(E.memory.buffer,p,b.length).set(b);const rc=S('prepare');tape.push(['prepare',[sha],rc]);return rc;}
const old=fs.readFileSync(P+'/controller-tape.ndjson','utf8').trim().split('\n').map(l=>JSON.parse(l));let west;
for(const [op,a,expected] of old){
 if(op==='reset'){throw Error('unexpected fresh world');}
 if(op==='pose'){assert.deepEqual(state(), [...expected,0,0]);if(r(9)===-12&&r(0)<-1023.34){break;}continue;}
 const val=op==='prepare'?prep(bin(P+'/'+a[0]+'.bin')):op==='advance'?call(op,BigInt(a[0]),...a.slice(1)):call(op,...a); assert.equal(val,expected,op);
 if(op==='prepare'&&val===0){const b=bin(P+'/'+a[0]+'.bin');if(b.readBigInt64LE(104)===-12n)west=b;}
}
assert(west);console.log('started',info().slice(0,16));
let serial=100,distance=0,steps=0,maxY=0,seams=[],seenDry=0,outer=0;
const u32=n=>{let b=Buffer.alloc(4);b.writeUInt32LE(n);return b;}, sections=['nature-1_0.bin','water-1_0.json','water-1_-1.json'].map(n=>bin(P+'/'+n));
const packet=(mode,parts=sections)=>{const b=Buffer.from(west);b.writeUInt32LE(serial,100);b.writeBigInt64LE(BigInt(mode),104);return mode===-13?Buffer.concat([b,Buffer.from('WTC1'),...parts.flatMap(s=>[u32(s.length),s])]):b;};
function go(x,z,tol=.08){let stuck=0;for(let i=0;i<19000;i++){const p=[r(0),r(1),r(2)],d=Math.hypot(x-p[0],z-p[2]);if(d<=tol&&r(3)===1){console.log('arrived',r(0),r(2),'tick',r(5));state();return;}
assert.equal(call('advance',16666667n,.85*(x-p[0])/d,.85*(z-p[2])/d,0),0);let q=[r(0),r(1),r(2)],hd=Math.hypot(q[0]-p[0],q[2]-p[2]);assert.equal(r(6),0);assert.equal(r(7),0);if((q[0]<-1100)!==(p[0]<-1100))seams.push({before:p,after:q,tick:r(5)}); if(hd<.0002){stuck++;if(stuck>20)throw Error('stuck '+JSON.stringify([q,x,z]));}else stuck=0;
distance+=hd;maxY=Math.max(maxY,Math.abs(q[1]-p[1]));steps++;if(r(23)===3)outer++;if(r(23)===1)seenDry++;if(steps%50===0)state();
}throw Error('limit '+JSON.stringify(info()));}
function stage(mode,roll=false){
 const p=info();const fixed=[0,1,2,3,5,6,7,8,11,12,14,15,19,23];const before=fixed.map(i=>p[i]);serial++;assert.equal(prep(packet(mode)),0,'valid extension refused mode='+mode+' pose='+p);assert.equal(call('validate',serial),0);assert.equal(call('commit',serial),0);assert.deepEqual(fixed.map(i=>r(i)),before);assert.equal(call('advance',16666667n,0,0,0),1);
 if(roll){assert.equal(call('rollback',serial),0);assert.deepEqual(info(),p);assert.equal(prep(packet(mode)),1);serial++;assert.equal(prep(packet(mode)),0);assert.equal(call('commit',serial),0);}
 assert.equal(call('seal',serial),0);assert.deepEqual(fixed.map(i=>r(i)),before);assert.equal(r(9),mode);assert.equal(r(28),mode===-13?6:0);assert.equal(r(29),mode===-13?1200:0);state();
}
assert.equal(prep(packet(-13)),1);
const targets=process.env.TARGETS?JSON.parse(process.env.TARGETS):[[-1025,475],[-1086,475]];
for(const p of targets)go(...p); const here=[r(0),r(2)];
serial++;for(const pos of [0,1,2]){const bad=sections.map(b=>Buffer.from(b));bad[pos][100]^=1;assert.notEqual(prep(packet(-13,bad)),0);}
const xtra=packet(-13);assert.notEqual(prep(Buffer.concat([xtra,Buffer.alloc(1)])),0);assert.notEqual(prep(xtra.subarray(0,-50)),0);
let fake=Buffer.from(xtra);fake.writeUInt32LE(1,116);assert.notEqual(prep(fake),0);
stage(-13,true);
go(-1380,here[1]);assert.equal(r(23),3);serial++;assert.equal(prep(packet(-12)),1);
// Both orthogonal and distal natural travel limits retain last fully accepted tick;
// try to step through 40 times, do not accept even a partial step, then return normally.
const guards=[];function stop(dx,dz){for(let i=0;i<80;i++){
 const before=info();assert.equal(call('advance',16666667n,dx,dz,0),0);
 if(r(7)===1){const p=info();assert.deepEqual(p.slice(0,7),before.slice(0,7));
 for(let k=0;k<40;k++){assert.equal(call('advance',16666667n,dx,dz,0),0);assert.deepEqual(info(),p);}
 guards.push({pose:p.slice(0,3),tick:p[5],input:[dx,dz]});state();return;}
 }throw Error('expected retained guard');}
go(-1399.45,here[1]);stop(-.85,0);go(-1380,here[1]);
go(-1380,400.55);stop(0,-.85);go(-1380,here[1]);go(here[0],here[1]);stage(-12,true);assert.equal(seams.length,2);
assert(r(6)===0&&r(12)===2&&r(15)===1&&r(19)===1&&outer>4000);
fs.mkdirSync(R+'/tape',{recursive:true});for(const [id,b] of inputs)fs.writeFileSync(R+'/tape/'+id+'.bin',b);fs.writeFileSync(R+'/tape/controller-tape.ndjson',tape.map(i=>JSON.stringify(i)).join('\n')+'\n');
console.log(JSON.stringify({code:sh(bin(wasm)),schema:'WTC1/A07',steps,distance,maxY,outer,seenDry,seams,guards,final:info(),negative:'wrong window/variants/truncated/source/stray/stale/provisional advance and rollback proved'}));
