import {createRenderer} from "./renderer.js";
import {loadScene} from "./scene-loader.mjs";
const $=id=>document.getElementById(id);
let engine, camera, meta, scene, cursor=0, route=[], playing=false, drag=null;
const query=new URLSearchParams(location.search);
const status=s=>$("status").textContent=s;
function look(e){
    if(!drag||!engine)return;
    const dx=e.clientX-drag[0],dy=e.clientY-drag[1];
    camera.yawCd=((camera.yawCd+Math.round(dx*30)+18000)%36000+36000)%36000-18000;
    camera.pitchCd=Math.max(-8500,Math.min(8500,camera.pitchCd-Math.round(dy*30)));
    drag=[e.clientX,e.clientY];engine.setCamera(camera);
}
function attach(c){
    c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY];};
    c.onpointermove=look;c.onpointerup=c.onpointercancel=c.onlostpointercapture=()=>{drag=null;};
}
function at(i){
    cursor=Math.max(0,Math.min(route.length-1,i));
    const a=route[cursor],b=route[Math.min(cursor+1,route.length-1)];
    if(a[0]!==b[0]||a[2]!==b[2]){
        camera.yawCd=(Math.round(Math.atan2(b[0]-a[0],a[2]-b[2])*18000/Math.PI)+18000)%36000-18000;
    }
    camera.eyeCm=a;engine.setCamera(camera);$("route").value=String(cursor);
}
try{
    ({scene,camera,meta}=await loadScene("./scene.json"));
    const original=structuredClone(camera);
    // Actual sampled A04 approach + separate recorded A07 controller trace.
    const approach=meta.approach.map(q=>[q[0],q[1]+165,q[2]]);
    route=approach;
    engine=await createRenderer($("view"),{wasmUrl:"./strata_a02.wasm",scene,camera,
      backend:query.get("backend")??"auto",cull:query.get("cull")!=="off",onStatus:status,onCanvasChanged:attach,
      onFrame:s=>{$("metrics").textContent=JSON.stringify({backend:s.backend,triangles:s.triangles,draws:s.drawCalls,
        chunks:s.totalChunks,meshBytes:s.gpuMeshBytes,atlasBytes:s.gpuAtlasBytes,frameMs:s.frameMs,submitMs:s.cpuSubmitMs});}});
    attach(engine.canvas);
    window.STRATA_S1={engine,scene,meta,get camera(){return structuredClone(camera);}};
    $("world").textContent=scene.worldId;
    $("route").max=String(route.length-1);
    $("route").oninput=()=>{playing=false;at(Number($("route").value));};
    $("quality").onchange=()=>engine.setQuality(Number($("quality").value));
    $("pause").onchange=()=>engine.pause($("pause").checked);
    $("reset").onclick=()=>{playing=false;camera=structuredClone(original);engine.setCamera(camera);cursor=0;$("route").value="0";};
    $("play").onclick=()=>{playing=!playing;};
    $("trace").disabled=!meta.trace.length;
    $("trace").onchange=()=>{playing=false;route=$("trace").checked?meta.trace:approach;$("route").max=String(route.length-1);at(0);};
    $("reload").onclick=async()=>{try{await engine.replaceScene(scene);status("Scene replacement succeeded");}catch(e){status(String(e));}};
    const timer=setInterval(()=>{if(playing&&!$("pause").checked){if(cursor+1<route.length)at(cursor+1);else playing=false;}},100);
    addEventListener("pagehide",()=>{clearInterval(timer);engine.dispose();},{once:true});
    document.documentElement.dataset.ready="true";
}catch(e){status("S1 unavailable: "+e.message);document.documentElement.dataset.ready="error";throw e;}
