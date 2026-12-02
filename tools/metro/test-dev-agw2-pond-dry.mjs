
import {readFile} from 'node:fs/promises';
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [root,prior,overlays,wasm,pondPath,fixturePath]=process.argv.slice(2);
if(!fixturePath)throw Error('usage: node test-dev-agw2-pond-dry.mjs AGW2_PLAYER AGW1_PLAYER OVERLAY_DIR AGW2_WASM WPD1_RAW FIXTURE');
const {openWestUnified,unifiedPacket}=await import(pathToFileURL(join(resolve(root),'west-source-v2.mjs')));
const file=async u=>{const path=new URL(u).pathname,n=path.split('/').at(-1);
 const location=n.startsWith('agw2-house-')?join(overlays,n.slice(11,15)+'-expected.json'):
 join(n==='agc3-ensemble-receipt.json'?root:prior,path.slice(1));
 return new Response(await readFile(location));};
const source=await openWestUnified({url:new URL('http://127.0.0.1/'),fetchAsset:file});
const sha=b=>createHash('sha256').update(b).digest('hex');
const wb=await readFile(wasm);assert.equal(sha(wb),'c89a485de0b31435cec52042265f6472ee9f25124cfc86368b396bfef5ad5f73');
const pall=await readFile(pondPath);
assert.equal(sha(pall),'e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03');
const fixture=JSON.parse(await readFile(fixturePath,'utf8'));
assert.equal(fixture.pond_content_sha256,JSON.parse(pall).content_sha256);
const {instance:{exports:e}}=await WebAssembly.instantiate(wb);
const windows=new Map();
for(const w of [-12,-11,-10,-9])windows.set(w,await source.window(w));
const f=k=>e['a07_unified2_'+k],read=()=>Array.from({length:26},(_,i)=>f('read')(i)),stable=()=>read().map((v,i)=>i===21||i===22?null:v);
const pkt=(r,w,h=1,a=1)=>unifiedPacket(windows.get(w),r,{heavy:h,historic:a},1);
function prep(b){const p=f('reserve')(b.length);assert(p>0);new Uint8Array(e.memory.buffer,p,b.length).set(b);return f('prepare')();}
const reject=b=>assert.notEqual(prep(b),0);
const step=(x=0,z=0)=>f('advance')(16666667n,x,z,0);
const spans=new Map([[-12,[-1100,-1000]],[-11,[-1020,-970]],[-10,[-980,-900]],[-9,[-910,-700]]]);
let rev=1,frame='tower outdoor street',traveled=0,maxY=0,swaps=[];
assert.equal(prep(pkt(1,-10)),0);assert.equal(f('commit')(1),0);assert.equal(f('seal')(1),0);
const start=read();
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

 swaps.push({from:a[9],to:w,x:b[0],z:b[2],count:b[10],b481:b[24],h736:b[25],tick:b[5],rollback:roll});
}
function go(x,z,tol=.062){
 for(let i=0;i<6000;i++){
  const p=read(),dx=x-p[0],dz=z-p[2],d=Math.hypot(dx,dz);
  if(d<=tol&&p[3]===1)return p;
  assert.equal(d<=tol?step():step(.58*dx/d,.58*dz/d),0);
  const q=read(),hd=Math.hypot(q[0]-p[0],q[2]-p[2]),dy=Math.abs(q[1]-p[1]);

  assert(q[5]===p[5]+1&&q[6]===0&&q[7]===0&&hd<=.065&&dy<=.321,
    'same-controller route lost fixed movement '+JSON.stringify({p,q,x,z,frame}));
  traveled+=hd;maxY=Math.max(maxY,dy);
 }
 throw Error('combined route input budget '+JSON.stringify({x,z,frame,read:read()}));
}

const planned=fixture.actual_proof_commands_from_tower_cm.map(([x,z,w])=>[x/100,z/100,w]);
go(-962.5,450);const street=read();traveled=0;
for(const [x,z,next] of planned){
 frame='pond approach '+x+' '+z;const p=go(x,z,.027);
 assert.equal(p[23],1,'not original ground '+frame);
 if(next){switching(next,true);}
}

const end=read();
assert(end[0]>=-924.69&&end[0]<=-900.35&&end[2]>=400.35&&end[2]<=400.49);
assert(Math.abs(end[1]-762.16601)<.0002);
const outbound={traveled,swaps:swaps.slice()};
const reversed=fixture.actual_proof_commands_return_cm.map(([x,z,w])=>[x/100,z/100,w]);
for(const [x,z,next] of reversed){
 frame='return from shared dry-side overlap '+x+' '+z;const p=go(x,z,.027);
 assert.equal(p[23],1,'not original ground '+frame);
 if(next){switching(next,true);}
}
const returned=read(); assert(returned[9]===-10&&returned[6]===0&&returned[15]===0);
assert.equal(swaps.length,12);assert(Math.abs(traveled-fixture.receipt.roundtrip)<.01);assert.equal(returned[5],fixture.receipt.returned[5]);
assert.deepEqual(Object.fromEntries([...windows].map(([k,v])=>[k,v.tiles.map(t=>t.key)])),fixture.c1_windows);
console.log(JSON.stringify({status:'PASS',start,street,end,returned,outbound,swaps:swaps.slice(outbound.swaps.length),roundtrip:traveled,maxY,tileClosure:Object.fromEntries([...windows].map(([k,v])=>[k,v.tiles.map(t=>t.key)]))}));
