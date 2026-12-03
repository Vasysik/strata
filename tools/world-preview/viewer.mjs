import {createRenderer} from "./renderer.js";
const $=id=>document.getElementById(id);
const fetchBytes=async p=>{let r=await fetch(p);if(!r.ok)throw Error(p+" HTTP "+r.status);return new Uint8Array(await r.arrayBuffer());};
const info=await fetch("preview.json").then(r=>{if(!r.ok)throw Error("preview metadata");return r.json();});
const world=info.worldId, O=info.origin;
const localCenter=[(info.footprint[0][0]+info.footprint[1][0])/2,1200,(info.footprint[0][2]+info.footprint[1][2])/2];
let focus=localCenter.slice(),radius=3500,az=-.92,elevation=.30,renderer,drag=null,stairOnly=false;
const rangeMap=new Map();
const key=b=>b.sourceHash+":"+b.origin.map(String).join(",");
function floor(){return $("floor").value==="all"?null:Number($("floor").value);}
function spanVisible(c){
 const f=floor();if(stairOnly&&c.role!==3)return false;
 if($("walls").checked&&c.exterior)return false;
 if(f===null)return true;
 const low=f*270,high=low+270;
 return c.max[1]>low-20&&c.min[1]<high-15;
}
function ranges(){
 rangeMap.clear();
 for(const b of info.batches){
  let rr=[];
  if(b.kind===10){if($("ground").checked)rr=[[0,b.count]];}
  else for(const [first,count,cid] of b.spans){
   if(!spanVisible(info.bounds[cid]))continue;
   const last=rr.at(-1);
   if(last&&last[0]+last[1]===first)last[1]+=count;else rr.push([first,count]);
  }
  rangeMap.set(key(b),rr);
 }
}
function camera(){
 let eye=[focus[0]+radius*Math.sin(az)*Math.cos(elevation),focus[1]+radius*Math.sin(elevation),focus[2]+radius*Math.cos(az)*Math.cos(elevation)];
 let d=focus.map((v,i)=>v-eye[i]);
 return {worldId:world,eyeCm:eye.map((v,i)=>Math.round(v+O[i])),yawCd:((Math.round(Math.atan2(d[0],-d[2])*18000/Math.PI)+18000)%36000+36000)%36000-18000,pitchCd:Math.round(Math.atan2(d[1],Math.hypot(d[0],d[2]))*18000/Math.PI)};
}
function updateCamera(){renderer?.setCamera(camera());}
function preset(angle){
 let f=floor();focus=localCenter.slice();az=angle;
 if(f===null){radius=3500;elevation=.30;}
 else{focus[1]=f*270+80;radius=1750;elevation=1.0;}
 updateCamera();
}
function updatePortals(){
 const f=floor(),sel=$("portal"),old=sel.value;sel.replaceChildren(new Option("Выбрать...",""));
 for(const p of info.portals){
  if(f!==null&&(p.max[1]<f*270||p.min[1]>=(f+1)*270))continue;
  sel.add(new Option((p.kind===2?"Лестница":p.kind===4?"Площадка":"Проём")+" "+p.id.slice(0,9),p.id));
 }
 if([...sel.options].some(o=>o.value===old))sel.value=old;
}
function applyFloor(){
 stairOnly=false;if(floor()!==null){$("walls").checked=true;$("ground").checked=false;}
 else{$("walls").checked=false;$("ground").checked=true;}
 ranges();updatePortals();let f=floor()??0;
 $("floor-link").href="building/floor-"+f+".svg";$("floorplan").src=$("floor-link").href;
 preset(-.92);
}
function markerOverlay(matrix,anchor){
 const svg=$("overlay");if(!$("portals").checked){if(svg.childNodes.length)svg.replaceChildren();return;}
 const ns="http://www.w3.org/2000/svg",frag=document.createDocumentFragment(),f=floor();
 for(const p of info.portals){
  if(f!==null&&(p.max[1]<f*270||p.min[1]>=(f+1)*270))continue;
  const v=p.min.map((x,i)=>(O[i]+(x+p.max[i])/2-Number(anchor[i]))*.01);
  const clip=[0,1,2,3].map(i=>matrix[i]*v[0]+matrix[i+4]*v[1]+matrix[i+8]*v[2]+matrix[i+12]);
  if(clip[3]<=0||Math.abs(clip[0])>clip[3]||Math.abs(clip[1])>clip[3]||Math.abs(clip[2])>clip[3])continue;
  const c=document.createElementNS(ns,"circle");c.setAttribute("cx",480+480*clip[0]/clip[3]);c.setAttribute("cy",270-270*clip[1]/clip[3]);c.setAttribute("r",p.id===$("portal").value?6:3);c.setAttribute("fill",p.blocked?"#ef856a":"#f2cd72");c.setAttribute("stroke","#1d2928");frag.append(c);
 }
 svg.replaceChildren(frag);
}
try{
 ranges();updatePortals();$("identity").textContent=world+"\n"+info.planHash;$("route").textContent=info.routeStatus;
 const records=await Promise.all(info.records.map(async r=>({...r,bytes:await fetchBytes(r.path)})));
 const scene={worldId:world,manifest:await fetchBytes("building/manifest.bin"),records,atlas:{worldId:world,sourceHash:info.planHash,row:0,albedo:await fetchBytes("neutral.rgba"),roughness:await fetchBytes("neutral.r8"),...info.atlas}};
 renderer=await createRenderer($("view"),{fixture:false,backend:"webgl",cull:false,previewSky:.24,wasmUrl:"./strata_a02.wasm",scene,camera:camera(),previewRanges:c=>rangeMap.get(key(c))??[],onPreviewMatrix:markerOverlay,onFrame:s=>{$("status").textContent=s.backend+" · "+s.triangles.toLocaleString("ru-RU")+" треугольников · "+s.drawCalls+" draw calls · диагностическая камера";}});
 const audit=await renderer.auditGpu();
 const expected=new Map(info.batches.map(b=>[key(b),b]));
 if(audit.worldId!==world||audit.batches.length!==6||audit.sourceCatalog.planHash!==info.planHash||Object.keys(audit.sourceCatalog.tileHashes).length!==4||!Object.entries(info.terrain).every(([k,h])=>audit.sourceCatalog.tileHashes[k]===h))throw Error("GPU source catalog mismatch");
 for(const b of audit.batches){const e=expected.get(key(b));if(!e||b.sha256!==e.sha256||b.count!==e.count||b.kind!==e.kind)throw Error("GPU range differs from A05");}
 const canvas=renderer.canvas;canvas.addEventListener("pointerdown",e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY];});
 canvas.addEventListener("pointermove",e=>{if(!drag)return;az-=(e.clientX-drag[0])*.009;elevation=Math.max(-.35,Math.min(1.43,elevation+(e.clientY-drag[1])*.006));drag=[e.clientX,e.clientY];updateCamera();});
 for(const type of ["pointerup","pointercancel","lostpointercapture"])canvas.addEventListener(type,()=>{drag=null;});
 canvas.addEventListener("wheel",e=>{e.preventDefault();radius=Math.max(300,Math.min(18000,radius*Math.exp(e.deltaY*.001)));updateCamera();},{passive:false});
 $("floor").onchange=applyFloor;for(const id of ["walls","ground"])$(id).onchange=ranges;
 $("whole").onclick=()=>{$("floor").value="all";applyFloor();};$("reset").onclick=()=>preset(-.92);
 for(const [id,a] of [["front",-Math.PI/2],["back",Math.PI/2],["left",0],["right",Math.PI]])$(id).onclick=()=>preset(a);
 $("stairs").onclick=()=>{stairOnly=!stairOnly;$("walls").checked=stairOnly||floor()!==null;$("ground").checked=!stairOnly&&floor()===null;
 if(stairOnly){$("portals").checked=false;$("portal").value="";$("portal-info").textContent="";}
 ranges();preset(-.92);
};
 $("portal").onchange=()=>{let p=info.portals.find(p=>p.id===$("portal").value);if(!p)return;$("portals").checked=true;focus=p.min.map((x,i)=>(x+p.max[i])/2);radius=650;elevation=.55;updateCamera();$("portal-info").textContent="ID "+p.id+" · "+(p.blocked?"закрыт":"открыт")+" · "+p.waypoints.length+" точек";};
 window.PREVIEW={ready:true,audit,stats:()=>renderer.getStats(),camera:()=>camera(),visible:()=>[...rangeMap.values()].flat().reduce((s,r)=>s+r[1],0),gpu:()=>renderer.auditGpu()};
}catch(e){$("error").textContent=String(e);window.PREVIEW={ready:false,error:String(e)};throw e;}
