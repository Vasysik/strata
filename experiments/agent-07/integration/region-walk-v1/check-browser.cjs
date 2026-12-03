// Harness only. Real A03/A07 WebAssembly in a Chromium module Worker, no game or rendering claim.
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const {createServer}=require("node:http"),{readFile}=require("node:fs/promises"),{join}=require("node:path");
(async()=>{
  const [src,phys,receipt,chrome]=process.argv.slice(2),expect=JSON.parse(await readFile(receipt,"utf8")).reports[0];
  const worker=`
  import {openWalkAdmission} from "/experiments/agent-07/integration/region-walk-v1/admission.mjs";
  import {makeWalk,runRoute} from "/experiments/agent-07/integration/region-walk-v1/route.mjs";
  const get=async p=>new Uint8Array(await(await fetch(p)).arrayBuffer());
  const sha=async b=>[...new Uint8Array(await crypto.subtle.digest("SHA-256",b))].map(x=>x.toString(16).padStart(2,"0")).join("");
  onmessage=async()=>{try{const w=await openWalkAdmission(await get("/nature.wasm"));
  const ad=await w.prepare(3,4,0,9,3,true);const a=runRoute(await makeWalk(await get("/walk.wasm"),ad.packet),ad);
  postMessage({nativeWasmPoseTraceSha256:await sha(a.trajectory),packetSha256:await sha(ad.packet),...a.summary});}
  catch(e){postMessage({error:String(e)})}};`;
  const m=new Map([["/",["text/html","<!doctype html><title>RGW1 QA</title>"]],["/worker.mjs",["text/javascript",worker]],["/nature.wasm",["application/wasm",await readFile(src)]],["/walk.wasm",["application/wasm",await readFile(phys)]]]);
  for(const [rel,base] of [["agent-03/nature-successor","../../../agent-03/nature-successor"],["agent-07/integration/region-walk-v1","."]]){
    for(const n of rel.startsWith("agent-03")?["region-ground.mjs","nature-regions.mjs"]:["route.mjs","admission.mjs"])m.set("/experiments/"+rel+"/"+n,["text/javascript",await readFile(join(__dirname,base,n))]);
  }
  const server=createServer((req,res)=>{const a=m.get(req.url);res.writeHead(a?200:404,{"Content-Type":a?.[0]??"text/plain"});res.end(a?.[1]??"not found")});
  await new Promise(ok=>server.listen(0,"127.0.0.1",ok));let browser;
  try{
    browser=await chromium.launch({executablePath:chrome||undefined,headless:true});
    const p=await browser.newPage();await p.goto("http://127.0.0.1:"+server.address().port);
    const result=await p.evaluate(()=>new Promise((res,rej)=>{const w=new Worker("/worker.mjs",{type:"module"}),timer=setTimeout(()=>{w.terminate();rej(Error("timeout"))},45000);w.onmessage=e=>{clearTimeout(timer);w.terminate();res(e.data)};w.onerror=e=>{clearTimeout(timer);w.terminate();rej(Error(e.message))};w.postMessage(null)}));
    assert(!result.error,result.error);for(const k of ["packetSha256","nativeWasmPoseTraceSha256","ticks","swaps","crossings","end"])assert.deepEqual(result[k],expect[k]);
    console.log(JSON.stringify({browser:"Chromium "+browser.version(),worker:true,...result,scope:"two original WASMs in a real browser worker, ordinary A07 axis input; no A10 game UI/screenshot/frame-time claim"},null,2));
  }finally{if(browser)await browser.close();await new Promise(ok=>server.close(ok))}
})().catch(err=>{console.error(err);process.exitCode=1});
