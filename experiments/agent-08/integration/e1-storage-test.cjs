"use strict";
// Native A09 storage + exact E1 codec + real Node WebCrypto.
// This test pumps frames over an in-process ordered queue, NOT WebRTC.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {spawnSync}=require("node:child_process");
const {webcrypto}=require("node:crypto");
if (!globalThis.crypto) Object.defineProperty(globalThis,"crypto",{value:webcrypto,configurable:true});
const E1=require("../web/e1.js");
const stage=path.resolve(process.argv[2]);
const exe=path.join(stage,"target/debug/e1-storage");
const manifest=path.join(stage,"manifest.hex");
const fixture=new Uint8Array(fs.readFileSync(path.join(stage,"event.stse")));
const world="921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e";
const id="5dadcfc6337fbdc04c0a3a9fd67e7e9dcfdbff7bf8ca79fbf953f86c45a6158f";
const region=[-1n,2n], hex=b=>Buffer.from(b).toString("hex");
function storage(name){
  const file=path.join(stage,name+".snapshot");
  const call=(r,op,args=[],input="")=>{
    const p=spawnSync(exe,[file,manifest,...r.map(String),op,...args],{input,encoding:"utf8",timeout:10000,maxBuffer:1024*1024});
    if(p.status!==0)throw Error("A09 storage failed: "+p.stderr);
    return p.stdout.trim()?p.stdout.trim().split("\n"):[];
  };
  const rows=lines=>lines.map(line=>{const [id,digest]=line.split(" ");return {id,digest};});
  const input=entries=>entries.map(e=>e.id+" "+e.digest).join("\n");
  return {
    inventory(r,cursor,expected){
      const [head,...rest]=call(r,"inventory",[cursor??"-",expected??"-"]);
      const [snapshot,more,restart]=head.split(" ");
      return {snapshot,more:more==="1",restart:restart==="1",entries:rows(rest)};
    },
    wants(r,entries){return rows(call(r,"wants",[],input(entries)));},
    exactFrame(r,e){
      const [value]=call(r,"exact",[e.id,e.digest]);
      return value==="missing"||value==="changed"?value:new Uint8Array(Buffer.from(value,"hex"));
    },
    durableBatch(r,entries){
      return call(r,"batch",[],entries.map(e=>e.id+" "+e.digest+" "+hex(e.frame)).join("\n")).map(row=>{
        const [id,digest,evidence,status]=row.split(" ");return {id,digest,evidence,status};
      });
    }
  };
}
async function main(){
  const source=storage("e1-source"),sink=storage("e1-sink");
  const digest=hex(new Uint8Array(await crypto.subtle.digest("SHA-256",fixture)));
  const seed=source.durableBatch(region,[{id,digest,frame:fixture}]);
  assert.equal(seed[0].evidence,"persisted");
  assert.equal(seed[0].status,"applied");
  const alternate=new Uint8Array(fs.readFileSync(path.join(stage,"alternate.stse")));
  const alternateDigest=hex(new Uint8Array(await crypto.subtle.digest("SHA-256",alternate)));
  assert.equal(sink.durableBatch(region,[{id,digest:alternateDigest,frame:alternate}])[0].evidence,"persisted");
  const a=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
  const b=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
  const ka=hex(new Uint8Array(await crypto.subtle.exportKey("raw",a.publicKey)));
  const kb=hex(new Uint8Array(await crypto.subtle.exportKey("raw",b.publicKey)));
  const na="11".repeat(16),nb="22".repeat(16),groups=new Map([[kb,"review-operator-b"]]);
  const queue=[],receipts=[],states=[];
  let provider,receiver;
  const opts={world,operatorGroups:groups,scopeValid:r=>r[0]===region[0]&&r[1]===region[1]};
  provider=new E1.Session({...opts,storage:source,localKey:ka,remoteKey:kb,localNonce:na,remoteNonce:nb,
    privateKey:a.privateKey,send:(kind,payload)=>{queue.push([receiver,kind,payload]);return true;},onReceipt:r=>receipts.push(r)});
  receiver=new E1.Session({...opts,storage:sink,localKey:kb,remoteKey:ka,localNonce:nb,remoteNonce:na,
    privateKey:b.privateKey,send:(kind,payload)=>{queue.push([provider,kind,payload]);return true;},onState:s=>states.push(s)});
  await receiver.pull(region);
  const seen=[];let captured;
  for(let n=0;queue.length&&n<20;n++){
    const [target,kind,payload]=queue.shift();seen.push(kind);
    if(kind===12)captured=payload;
    await target.receive(kind,payload);
  }
  assert.deepEqual(seen,[8,9,10,11,12]);
  assert.equal(receipts.length,1);
  assert.equal(receipts[0].entries[0].persistence,1);
  assert.equal(receipts[0].entries[0].view,2);
  assert.equal(receipts[0].group,"review-operator-b");
  assert.deepEqual(states,["scan-complete"]);
  assert.deepEqual(sink.exactFrame(region,{id,digest}),fixture);
  assert.equal(sink.durableBatch(region,[{id,digest:alternateDigest,frame:alternate}])[0].evidence,"changed");
  assert.equal(sink.exactFrame(region,{id,digest:alternateDigest}),"changed");
  assert.equal(source.inventory(region,null,null).snapshot,sink.inventory(region,null,null).snapshot);
  await assert.rejects(provider.receive(12,captured));
  // A new native process loads the actual persisted snapshot for every call.
  const corrupt=fixture.slice();corrupt[corrupt.length-1]^=1;
  const invalidDigest=hex(new Uint8Array(await crypto.subtle.digest("SHA-256",corrupt)));
  assert.equal(sink.durableBatch(region,[{id,digest:invalidDigest,frame:corrupt}])[0].evidence,"rejected");
  assert.deepEqual(sink.exactFrame(region,{id,digest}),fixture);
  console.log("A09 actual durable batch + signed E1 receipt + reload + tamper/replay PASS");
}
main().catch(e=>{console.error(e);process.exitCode=1;});
