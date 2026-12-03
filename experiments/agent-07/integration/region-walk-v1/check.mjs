import assert from "node:assert/strict";
import {readFile,writeFile,mkdir} from "node:fs/promises";
import {join} from "node:path";
import {createHash} from "node:crypto";
import {execFileSync} from "node:child_process";
import {openWalkAdmission} from "./admission.mjs";
import {openGroundRegions} from "../../../agent-03/nature-successor/region-ground.mjs";
import {makeWalk,runRoute,sample} from "./route.mjs";
const [srcPath,physPath,native,outDir]=process.argv.slice(2);
if(!outDir)throw Error("usage: node check.mjs A03_WASM RGW_WASM NATIVE_BINARY OUTPUT_DIRECTORY");
await mkdir(outDir,{recursive:true});
const src=new Uint8Array(await readFile(srcPath)),phys=await readFile(physPath),hash=b=>createHash("sha256").update(b).digest("hex");
const w=await openWalkAdmission(src),old=await openGroundRegions(src),raw=68+1681*32;
const badCode=src.slice();badCode[0]^=1;await assert.rejects(openWalkAdmission(badCode),/unadmitted/);
const err=code=>e=>e.code===code;
const [p,q]=await Promise.all([old.request(3,4),old.request(4,4)]);
const original=await w.prepare(3,4,0,9,3);
assert.deepEqual((await w.verifyCached(p,q,0,9,3)).packet,original.packet);
for(const [field,i,code] of [["sourceBytes",68+32*40+31,"SourceBinding"],["waterBytes",32,"SourceBinding"],["localPositionsCm",1,"Mesh"],["triangles",0,"Mesh"]]){
  const altered={...p,[field]:p[field].slice()};altered[field][i]^=1;await assert.rejects(w.verifyCached(altered,q,0,9,3),err(code));
}
await assert.rejects(w.prepare(3,4,0,13,2),err("WetGeometry")); // source-dry vertices, real water geometry touches potential body support
await assert.rejects(w.prepare(3,4,0,8,1),err("WetOrUnresolvedRecord"));await assert.rejects(w.prepare(3,4,0,0,1),err("Domain"));
const negatives={seamHydrologyByte:4,projectedWetFlag:5,sourceWaterHeight:5,wrongOrigin:3,wrongContext:2,truncated:1};
for(const [kind,code] of Object.entries(negatives)){
  let b=original.packet.slice();const o=20+68+32*(9*41+37);switch(kind){
  case "seamHydrologyByte":b[20+raw+68+31]^=1;break;
  case "projectedWetFlag":b[b.length-1]=0;break;
  case "sourceWaterHeight":b[o+4]^=1;break;
  case "wrongOrigin":b[20+44]^=1;break;case "wrongContext":b[20+8]^=1;break;case "truncated":b=b.slice(0,-1);break;
  }
  await makeWalk(phys,b,code);
}
const fresh=await openWalkAdmission(src),reports=[];
for(const [name,args] of [["east",[3,4,0,9,3]],["south",[-7,2,1,9,1]]]){
  const ad=await w.prepare(...args),rev=await fresh.prepare(...args,true);
  assert.deepEqual(ad.packet,rev.packet);assert.deepEqual(ad.cells,rev.cells);
  const a=runRoute(await makeWalk(phys,ad.packet),ad),b=runRoute(await makeWalk(phys,rev.packet),rev);
  assert.deepEqual(a.tape,b.tape);assert.deepEqual(a.trajectory,b.trajectory);
  const f=(ext)=>join(outDir,name+"."+ext);await writeFile(f("rgw"),ad.packet);await writeFile(f("tape"),a.tape);
  execFileSync(native,[f("rgw"),f("tape"),f("native")]);
  const nativeData=await readFile(f("native"));assert.deepEqual(new Uint8Array(nativeData),a.trajectory);
  const edge=await makeWalk(phys,ad.packet);assert.equal(edge.rgw_walk(NaN,0),10);
  let edgeTicks=0;
  for(;;){assert(edgeTicks++<1500);const before=sample(edge);const rc=edge.rgw_walk(ad.axis===0?-1:0,ad.axis===1?-1:0);
    if(rc!==0){assert.equal(rc,7);assert.deepEqual(sample(edge),before);break}}
  reports.push({name,regions:ad.regions,axis:ad.axis,row:ad.row,half:ad.half,sourceTriangles:4*ad.half,edgeRecordsCompared:41,packetBytes:ad.packet.byteLength,packetSha256:hash(ad.packet),tapeSha256:hash(a.tape),nativeWasmPoseTraceSha256:hash(a.trajectory),traceBytes:a.trajectory.byteLength,edgeStopAfter:edgeTicks-1,...a.summary});
}
console.log(JSON.stringify({schema:"RGW1/proof",sourceRevision:"cd0bf486c9d346fceda852c93ef284760960cb92",natureWasm:hash(src),physicsWasm:hash(phys),reports,negativeCodes:negatives,scope:"offline worker/controller ABI; not a linked player release, arbitrary walking, globally completed water, or infinite world"},null,2));
