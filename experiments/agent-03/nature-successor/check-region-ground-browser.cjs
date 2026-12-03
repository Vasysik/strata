// QA only. No game page, network service, production worker, or alternate scheduler.
const {chromium}=require("playwright");
const {createServer}=require("node:http");
const {readFile}=require("node:fs/promises");
const {join}=require("node:path");
const assert=require("node:assert/strict");
const worker=`
import {openGroundRegions,verifyGroundSeam} from "./region-ground.mjs";
onmessage=async e=>{try{
const begin=performance.now(),w=await openGroundRegions(new Uint8Array(await(await fetch("/nature.wasm")).arrayBuffer()));
const pages=[];for(const [x,z] of e.data)pages.push(await w.request(x,z));
const seamCount=verifyGroundSeam(pages[0],pages[1])+verifyGroundSeam(pages[1],pages[2]);
postMessage({pages,seamCount,elapsedMs:performance.now()-begin},pages.flatMap(p=>[p.sourceBytes.buffer,p.waterBytes.buffer,p.localPositionsCm.buffer,p.triangles.buffer]));
}catch(e){postMessage({error:String(e)})}};
`;
(async()=>{
  const [wasmPath,chromiumPath]=process.argv.slice(2);
  if(!wasmPath)throw Error("usage: node check-region-ground-browser.cjs A03_WASM [chromium_path]");
  const map=new Map([["/",["text/html","<!doctype html><title>A03 ground transfer check</title>"]],["/worker.mjs",["text/javascript",worker]],["/nature.wasm",["application/wasm",await readFile(wasmPath)]]]);
  for(const name of ["region-ground.mjs","nature-regions.mjs"])map.set("/"+name,["text/javascript",await readFile(join(__dirname,name))]);
  const server=createServer((req,res)=>{const entry=map.get(req.url);res.writeHead(entry?200:404,{"Content-Type":entry?.[0]??"text/plain"});res.end(entry?.[1]??"not found");});
  await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));let browser;
  try{
    browser=await chromium.launch({executablePath:chromiumPath||undefined,headless:true,args:["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]});
    const page=await browser.newPage();await page.goto("http://127.0.0.1:"+server.address().port);
    const result=await page.evaluate(async()=>{
      const worker=new Worker("/worker.mjs",{type:"module"});
      const out=await new Promise((ok,bad)=>{const t=setTimeout(()=>bad(Error("worker timeout")),45000);
        worker.onerror=e=>{clearTimeout(t);bad(Error(e.message))};worker.onmessage=e=>{clearTimeout(t);ok(e.data)};
        worker.postMessage([[-2,0],[-2,1],[-1,1]])}).finally(()=>worker.terminate());
      if(out.error)throw Error(out.error);
      const gl=document.createElement("canvas").getContext("webgl2");
      if(!gl)throw Error("WebGL2 absent");let verifiedGpuBytes=0;
      for(const p of out.pages){
        if(p.originCm[0]!==BigInt(p.rx)*400000n||p.originCm[1]!==BigInt(p.rz)*400000n)throw Error("origin transfer");
        for(const [data,target] of [[p.localPositionsCm,gl.ARRAY_BUFFER],[p.triangles,gl.ELEMENT_ARRAY_BUFFER]]){
          const buf=gl.createBuffer();gl.bindBuffer(target,buf);gl.bufferData(target,data,gl.STATIC_DRAW);
          const got=new data.constructor(data.length);gl.getBufferSubData(target,0,got);
          if(gl.getError()!==gl.NO_ERROR||got.some((x,i)=>x!==data[i]))throw Error("GPU readback mismatch");
          verifiedGpuBytes+=data.byteLength;gl.deleteBuffer(buf);
        }
      }
      return {wasmSha256:out.pages[0].wasmSha256,seamCount:out.seamCount,verifiedGpuBytes,
        requested:out.pages.map(p=>[p.rx,p.rz]),sourceHashes:out.pages.map(p=>p.natureSha256),
        scope:"module worker/transfer and actual WebGL2 buffer upload and readback; not draw/player/game physics"};
    });
    assert.equal(result.verifiedGpuBytes,3*(41*41*3*4+40*40*6*2));assert.equal(result.seamCount,82);
    assert.deepEqual(result.sourceHashes,["65e9d4ba65b3a92c205c21a5032b99ca76b70f9b5aba215e97fe20459c5d970a","2aaeaff215abd6e03078481658fea2171d00f9e78839c131c83578902f9f9932","fb288c4c47081a37a92f1149895dad66cd047aae52fc69fb44919b8137c7dd99"]);
    console.log(JSON.stringify({browser:"Chromium "+browser.version(),...result},null,2));
  }finally{if(browser)await browser.close();await new Promise(resolve=>server.close(resolve));}
})().catch(err=>{console.error(err);process.exitCode=1;});
