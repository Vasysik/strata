import {createRenderer} from "./renderer.js";
import {projectScene,worldUvPhase} from "./records.mjs";
import {boundedFetch,loadMaterialAtlas,neutralAtlas,texturedAtlas} from "./a02_materials.mjs";
const $=id=>document.getElementById(id);
const readJson=async path=>JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(
  await boundedFetch(new URL(path,location.href),256*1024)));
const state={ready:false,error:null,mode:null,busy:false};
window.STRATA_A06_REVIEW=state;
async function start(){
  const cfg=await readJson("review.json");
  if(cfg.schema!=="strata-a06-a02-review-v1"||!Array.isArray(cfg.records)||
      cfg.records.length<2||cfg.records.length>64)throw Error("Invalid S1 review config");
  const actual=await loadMaterialAtlas(new URL("material-atlas.json",location.href),cfg.expected);
  const manifest=await boundedFetch(new URL("manifest.bin",location.href),160);
  if(manifest.length!==160)throw Error("Bad manifest length");
  let bytes=0;
  const records=[];
  for(const entry of cfg.records){
    if(!/^records\/(building|terrain-[0-9]+)\.c1$/.test(entry.path)||
        ![4,10].includes(entry.kind)||!/^[0-9a-f]{64}$/.test(entry.sourceHash))
      throw Error("Invalid review record");
    const raw=await boundedFetch(new URL(entry.path,location.href),8_000_000-bytes);
    bytes+=raw.length;
    records.push({kind:entry.kind,sourceHash:entry.sourceHash,bytes:raw});
  }
  const building=records.filter(r=>r.kind===4);
  if(building.length!==1||building[0].sourceHash!==cfg.expected.source_hash)
    throw Error("Building source mismatch");
  const neutral=await neutralAtlas(actual), textured=texturedAtlas(actual);
  const scene=atlas=>({manifest,worldId:cfg.expected.world,records,atlas});
  // Exercise A02's actual negative validation, not a local imitation.
  const wasmResponse=await fetch("./strata_a02.wasm");
  if(!wasmResponse.ok)throw Error("A02 WASM fetch failed");
  const w=(await WebAssembly.instantiate(await wasmResponse.arrayBuffer(),{})).instance.exports;
  for(const key of ["worldId","sourceHash"]){
    let rejected=false;
    try{await projectScene(w,scene({...textured,[key]:"f".repeat(64)}));}
    catch(e){if(!String(e).includes("Atlas WorldId/source_hash mismatch"))throw e;rejected=true;}
    if(!rejected)throw Error("A02 accepted mismatched atlas "+key);
  }
  state.negativeIdentityChecks=true;
  const api=await createRenderer($("view"),{backend:"webgl",wasmUrl:"./strata_a02.wasm",
    scene:scene(neutral),camera:cfg.camera,onStatus:s=>{$("status").textContent=s;}});
  if(typeof api.auditGpu!=="function")throw Error("A02 #28 actual WebGL2 audit required");
  state.stats=()=>api.getStats();
  state.audit=async()=>{
    const result=await api.auditGpu();
    const phase=origin=>Array.from(worldUvPhase(origin.map(BigInt)));
    const near=(a,b)=>a.every((v,i)=>Math.abs(v-b[i])<1e-10);
    const cases=[["-999999999999","-1","123456789045"],["1","99","-101"]];
    if(!near(phase(cases[0]),[.01,.99,.45])||!near(phase(cases[1]),[.01,.99,.99]))
      throw Error("A02 negative world UV phase regression");
    const actualOrigins=result.batches.map(batch=>{
      const origin=batch.origin.map(BigInt);
      const measured=phase(batch.origin);
      const shifted=origin.map(v=>v-10000n).map(String);
      const expected=origin.map(v=>Number((v%100n+100n)%100n)/100);
      if(!near(measured,expected)||!near(measured,phase(shifted)))
        throw Error("A02 world UV phase discontinuity");
      return {origin:batch.origin,phase:measured};
    });
    return {gpu:result,uv:{negativeCases:cases.length,actualOrigins,
      scope:"A02 JS phase input; not shader pixel continuity proof"}};
  };
  state.camera=cfg.camera;
  state.views=[{name:"exterior",camera:cfg.camera},...(cfg.interior_views??[])];
  state.setView=name=>{
    const view=state.views.find(v=>v.name===name);
    if(!view||state.busy)throw Error("Invalid review viewpoint");
    api.setCamera(view.camera);state.camera=view.camera;
  };
  state.expected=cfg.expected;
  state.sourceHashes=records.map(r=>r.sourceHash);
  state.digests={neutral:{albedo:neutral.albedoSha256,roughness:neutral.roughnessSha256},
    textured:{albedo:textured.albedoSha256,roughness:textured.roughnessSha256}};
  state.mode="neutral";
  function label(){
    $("details").textContent=state.mode==="neutral"?"BEFORE · flat per-material average":
      "AFTER · actual A06 procedural albedo + roughness";
    $("source").textContent="World "+cfg.expected.world+" · BuildingPlan "+cfg.expected.source_hash;
  }
  state.setMode=async mode=>{
    if(!["neutral","textured"].includes(mode)||state.busy)throw Error("Invalid review mode");
    state.busy=true;$("neutral").disabled=$("textured").disabled=true;
    try{
      await api.replaceScene(scene(mode==="neutral"?neutral:textured));
      api.setCamera(state.camera);
      state.mode=mode;label();
    } finally {state.busy=false;$("neutral").disabled=$("textured").disabled=false;}
  };
  for(const mode of ["neutral","textured"])$(mode).onclick=()=>state.setMode(mode).catch(fail);
  $("neutral").disabled=$("textured").disabled=false;
  state.ready=true;label();
  addEventListener("pagehide",()=>api.dispose(),{once:true});
}
function fail(e){state.ready=false;state.error=String(e);$("status").textContent="ERROR: "+e.message;console.error(e);}
start().catch(fail);
