"use strict";
const E1=require("./web/e1.js");
const assert=require("node:assert/strict");
const {webcrypto}=require("node:crypto");
if (!globalThis.crypto) Object.defineProperty(globalThis,"crypto",{value:webcrypto,configurable:true});
const hex=b=>Buffer.from(b).toString("hex");
const id=n=>n.toString(16).padStart(64,"0");
const entry=n=>({id:id(n),digest:id(n+1000)});
const base={region:[-1n,2n],round:"12".repeat(16),request:0};
const entries=Array.from({length:64},(_,i)=>entry(i+1));
const query={...base,kind:8,cursor:null,expected:null};
const page={...base,kind:9,snapshot:id(100),flags:1,entries};
const req={...base,kind:10,request:1,entries:entries.slice(0,32)};
const batch={...req,kind:11,entries:req.entries.map(e=>({...e,result:0,frame:new Uint8Array(1512)}))};
const receipt={...req,kind:12,operator:id(1234),counter:0n,entries:req.entries.map(e=>({...e,persistence:1,view:2,reason:0})),signature:new Uint8Array(64)};
for(const [m,n] of [[query,101],[page,4167],[req,2086],[batch,50566],[receipt,2286]]){
  const wire=E1.encode(m);
  assert.equal(wire.length,n);
  assert.deepEqual(E1.decode(m.kind,wire),m);
  assert.throws(()=>E1.decode(m.kind,wire.slice(0,-1)));
  assert.throws(()=>E1.decode(m.kind,Uint8Array.from([...wire,0])));
}
assert.throws(()=>E1.encode({...req,entries:[entry(2),entry(1)]}));
assert.throws(()=>E1.encode({...page,entries:[...entries,entry(65)]}));
assert.throws(()=>E1.encode({...page,entries:[],flags:1}));
assert.throws(()=>E1.encode({...batch,entries:[{...entry(1),result:1,frame:new Uint8Array(232)}]}));
assert.throws(()=>E1.encode({...receipt,entries:[{...entry(1),persistence:0,view:2,reason:0}]}));
let clock=0;
const ledger=new E1.Ledger(r=>r[0]===-1n&&r[1]===2n,()=>clock);
ledger.start(query,"pull");
assert.throws(()=>ledger.start(query,"pull"));
ledger.page(page,"pull");
assert.throws(()=>ledger.request({...req,entries:[entry(99)]},"pull"));
/* Invalid requests are fatal at the transport boundary; use a fresh ledger. */
const l=new E1.Ledger(()=>true,()=>clock);
l.start(query,"pull");l.page(page,"pull");l.request(req,"pull");l.batch(batch,"pull");
l.receipt(receipt,"pull");
assert.throws(()=>l.receipt(receipt,"pull"));
const req2={...req,request:2,entries:entries.slice(32)};
const batch2={...req2,kind:11,entries:req2.entries.map(e=>({...e,result:0,frame:new Uint8Array(232)}))};
const receipt2={...receipt,request:2,counter:1n,entries:req2.entries.map(e=>({...e,persistence:1,view:1,reason:4}))};
l.request(req2,"pull");l.batch(batch2,"pull");l.receipt(receipt2,"pull");
const q2={...query,request:3,cursor:entries.at(-1).id,expected:page.snapshot};
l.query(q2,"pull");
assert.equal(l.page({...page,request:3,snapshot:id(101),flags:2,entries:[]},"pull"),null);
assert.throws(()=>l.start(query,"pull"));
const exp=new E1.Ledger(()=>true,()=>clock);exp.start(query,"serve");clock=30001;
assert.throws(()=>exp.page(page,"serve"));
console.log("E1 exact five widths, negative codec, ordered pagination, replay and expiry PASS");
async function signatures(){
  const issuer=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
  const recipient=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
  const issuerKey=hex(new Uint8Array(await crypto.subtle.exportKey("raw",issuer.publicKey)));
  const recipientKey=hex(new Uint8Array(await crypto.subtle.exportKey("raw",recipient.publicKey)));
  const ctx={world:id(99),issuer:issuerKey,recipient:recipientKey,recipientNonce:"56".repeat(16),
    issuerNonce:"78".repeat(16),operatorGroups:new Map([[issuerKey,"operator-a"]]),
    round:base.round,request:1,region:base.region,lastCounter:-1n,entries:req.entries};
  const payload=await E1.signReceipt({...receipt,operator:issuerKey},ctx,issuer.privateKey);
  const result=await E1.verifyReceipt(payload,ctx);
  assert.equal(result.group,"operator-a");
  await assert.rejects(E1.verifyReceipt(payload,{...ctx,lastCounter:0n}));
  await assert.rejects(E1.verifyReceipt(payload,{...ctx,recipientNonce:"90".repeat(16)}));
  await assert.rejects(E1.verifyReceipt(payload,{...ctx,issuerNonce:"90".repeat(16)}));
  await assert.rejects(E1.verifyReceipt(payload,{...ctx,operatorGroups:new Map()}));
  await assert.rejects(E1.verifyReceipt(payload,{...ctx,entries:[entry(99)]}));
  const tampered=payload.slice();tampered[tampered.length-1]^=1;
  await assert.rejects(E1.verifyReceipt(tampered,ctx));
  console.log("E1 actual Ed25519 receipt, wrong nonce/operator/request/counter/signature rejected PASS");
}
signatures().catch(e=>{console.error(e);process.exitCode=1;});
