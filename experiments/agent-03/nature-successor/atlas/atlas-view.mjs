import {REGION_CM as R,regionAt} from "../region-ground.mjs";
import {TILE_PIXELS,MIN_RX,MAX_RX,inDomain,visible,camera,worldAt,zoomAt,key,groundAt} from "./atlas-data.mjs";
const $=id=>document.getElementById(id),cv=$("map"),ctx=cv.getContext("2d",{alpha:false});
let w=0,h=0,dpr=1,c={x:-90000,z:50000,s:0},visibleKeys=[],queue=[],wanted=new Set();
let worker,inflight=null,job=0,stopped="",frame=0,drag=null,sel=null,completed=0;
const tiles=new Map(),fail=new Map(),MAX_RESIDENT=48,HALO=11000;
const format=(v,n=1)=>v.toLocaleString("ru-RU",{minimumFractionDigits:n,maximumFractionDigits:n});
const meter=(v)=>format(v/100,2)+" м";
function redraw(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;draw()})}
function replan(){
  c=camera(c,w,h);visibleKeys=visible(c,w,h);
  const primary=new Set(visibleKeys.map(p=>key(...p)));
  // A half-open owner can lie just offscreen; the longest source edge spans 100 m per axis.
  queue=[...visibleKeys,...visible(c,w,h,HALO).filter(p=>!primary.has(key(...p)))];
  wanted=new Set(queue.map(p=>key(...p)));
  for(const k of fail.keys())if(!wanted.has(k))fail.delete(k);
  for(const k of wanted)if(tiles.has(k)){const t=tiles.get(k);tiles.delete(k);tiles.set(k,t)}
  trim();pump();redraw();
}
function trim(){
  if(tiles.size<=MAX_RESIDENT)return;
  for(const k of tiles.keys())if(!wanted.has(k)){tiles.delete(k);if(tiles.size<=MAX_RESIDENT)break}
}
function pump(){
  if(!worker||inflight||stopped)return;
  const p=queue.find(([x,z])=>!tiles.has(key(x,z))&&!fail.has(key(x,z)));if(!p)return;
  inflight={id:++job,rx:p[0],rz:p[1]};worker.postMessage(inflight);
}
function startWorker(){
  worker?.terminate();inflight=null;worker=new Worker(new URL("./atlas-worker.mjs",import.meta.url),{type:"module"});
  worker.onerror=e=>{stopped=e.message||"Сбой рабочего потока";inflight=null;worker.terminate();redraw()};
  worker.onmessage=({data:t})=>{
    if(!inflight||t.id!==inflight.id)return;
    const k=key(inflight.rx,inflight.rz);inflight=null;
    if(t.error){if(wanted.has(k))fail.set(k,t.error)}
    else if(k!==key(t.rx,t.rz)){stopped="Несовпадение координат ответа";worker.terminate()}
    else if(wanted.has(k)){
      try{
        const surface=document.createElement("canvas");surface.width=surface.height=TILE_PIXELS;
        surface.getContext("2d").putImageData(new ImageData(t.rgba,TILE_PIXELS,TILE_PIXELS),0,0);
        const coast=new Path2D(),wet=t.water;
        for(const [a,b,c] of wet.faces){coast.moveTo(...wet.xy[a]);coast.lineTo(...wet.xy[b]);coast.lineTo(...wet.xy[c]);coast.closePath()}
        const paths=[new Path2D(),new Path2D()];
        for(const [x,z,ex,ez,,,kind] of wet.edges){const p=paths[+(kind===3)];p.moveTo(x,z);p.lineTo(ex,ez)}
        tiles.set(k,{rx:t.rx,rz:t.rz,surface,coast,paths,raw:t.raw,nature:t.nature,hydro:t.hydro,
          context:t.context,wasm:t.wasm,faces:wet.faces.length,channels:wet.edges.length});
        completed++;trim();
      }catch(e){fail.set(k,String(e))}
    }
    pump();redraw();
  };
}
function project(x,z){return [(x-c.x)/c.s+w/2,(z-c.z)/c.s+h/2]}
function resize(){
  const rect=cv.getBoundingClientRect();w=Math.max(1,rect.width);h=Math.max(1,rect.height);dpr=Math.min(devicePixelRatio||1,2);
  cv.width=Math.round(w*dpr);cv.height=Math.round(h*dpr);if(!c.s)c.s=R*1.5/Math.max(w,h);
  replan();
}
function draw(){
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle="#b9baaa";ctx.fillRect(0,0,w,h);
  const snap=v=>Math.round(v*dpr)/dpr;
  for(const [rx,rz] of visibleKeys){
    const t=tiles.get(key(rx,rz));if(!t)continue;
    const [x,z]=project(rx*R,rz*R),[ex,ez]=project((rx+1)*R,(rz+1)*R);
    ctx.drawImage(t.surface,snap(x),snap(z),snap(ex)-snap(x),snap(ez)-snap(z));
  }
  if($("hydro").checked){
    // Draw surfaces first, all centerlines second, including offscreen half-open owners.
    for(const pass of [0,1])for(const [rx,rz] of queue){
      const t=tiles.get(key(rx,rz));if(!t)continue;const [x,z]=project(rx*R,rz*R);
      ctx.setTransform(dpr/c.s,0,0,dpr/c.s,x*dpr,z*dpr);
      if(!pass){ctx.fillStyle="#377789";ctx.fill(t.coast)}
      else {ctx.lineCap="round";ctx.lineJoin="round";
        for(let i=0;i<2;i++){ctx.strokeStyle=i?"#255e75":"#487b88";ctx.lineWidth=(i?1.8:1.04)*c.s;ctx.stroke(t.paths[i])}}
    }
  }
  ctx.setTransform(dpr,0,0,dpr,0,0);
  if(sel){const [x,z]=project(...sel);ctx.beginPath();ctx.arc(x,z,5,0,2*Math.PI);
    ctx.strokeStyle="#f5ecda";ctx.lineWidth=4;ctx.stroke();ctx.strokeStyle="#a44528";ctx.lineWidth=2;ctx.stroke();
    ctx.beginPath();ctx.moveTo(x-9,z);ctx.lineTo(x-5,z);ctx.moveTo(x+5,z);ctx.lineTo(x+9,z);ctx.moveTo(x,z-9);ctx.lineTo(x,z-5);ctx.moveTo(x,z+5);ctx.lineTo(x,z+9);ctx.stroke()}
  const target=c.s*Math.min(w/4,95),sub=10**Math.floor(Math.log10(target)),sc=([5,2,1].find(i=>i*sub<=target)||1)*sub;
  $("bar").style.width=(sc/c.s)+"px";$("scaletext").textContent=sc>=100000?format(sc/100000,sc%100000?1:0)+" км":format(sc/100,0)+" м";
  const loaded=queue.filter(p=>tiles.has(key(...p))).length,errors=fail.size;
  const status=$("status");status.dataset.ready=String(!stopped&&!errors&&loaded===queue.length);status.dataset.cache=tiles.size;
  status.dataset.completed=completed;status.dataset.pending=queue.length-loaded;
  status.textContent=stopped?"Ошибка: "+stopped:errors?"Ошибка региона: "+fail.values().next().value:
    loaded===queue.length?"Лист готов • "+loaded+" рег.":"Генерация • "+loaded+" / "+queue.length+" рег.";
  $("retry").hidden=(!errors&&!stopped)||(!worker&&!!stopped);const out=$("center");out.dataset.x=c.x;out.dataset.z=c.z;out.dataset.scale=c.s;
  out.textContent="Центр: X "+format(c.x/100000,2)+" / Z "+format(c.z/100000,2)+" км";readSelection();
}
function readSelection(){
  if(!sel)return;const [x,z]=sel,rx=Math.floor(x/R),rz=Math.floor(z/R),out=$("reading"),d=$("detail");
  const t=tiles.get(key(rx,rz)),local=[x-rx*R,z-rz*R];
  for(const k of ["heightCm","nature","hydro","standing","channel","flags","faces","edges"])delete out.dataset[k];
  out.dataset.x=x;out.dataset.z=z;out.dataset.rx=rx;out.dataset.rz=rz;
  if(!t){out.value="Нет данных региона";d.textContent=inDomain(rx)&&inDomain(rz)?"Измерение появится, когда регион виден и загружен.":"Вне области генератора.";return}
  const a=groundAt(t.raw,...local);
  Object.assign(out.dataset,{heightCm:a.heightCm,nature:t.nature,hydro:t.hydro,standing:a.standingWater,channel:a.channelCandidate,flags:a.flags,faces:t.faces,edges:t.channels});
  out.value="Высота: "+meter(a.heightCm);
  const site=a.standingWater?"Водоём":a.channelCandidate?"Возможное русло в треугольнике":"Суша";
  d.textContent=site+" • регион ["+rx+", "+rz+"] • X "+meter(x)+" / Z "+meter(z);
  d.title="A03 "+t.context+"; terrain "+t.nature+"; water "+t.hydro+"; flags 0x"+a.flags.toString(16);
}
function choose(px,py){sel=worldAt(c,w,h,px,py).map(Math.round);redraw()}
function delta(dx,dz){c={...c,x:c.x+dx*w*c.s*.65,z:c.z+dz*h*c.s*.65};replan()}
function zoom(f,px=w/2,py=h/2){c=zoomAt(c,w,h,f,px,py);replan()}
for(const [id,dx,dz] of [["west",-1,0],["east",1,0],["north",0,-1],["south",0,1]])$(id).onclick=()=>delta(dx,dz);
$("plus").onclick=()=>zoom(.7);$("minus").onclick=()=>zoom(1/.7);$("hydro").onchange=redraw;
$("retry").onclick=()=>{fail.clear();stopped="";startWorker();replan()};
for(const el of [$("rx"),$("rz")]){el.min=MIN_RX;el.max=MAX_RX}
$("locate").onsubmit=e=>{e.preventDefault();const rx=$("rx").valueAsNumber,rz=$("rz").valueAsNumber;
  if(!inDomain(rx)||!inDomain(rz))return;if(!worker){stopped="";startWorker()}c={...c,x:(rx+.5)*R,z:(rz+.5)*R};sel=null;for(const k of Object.keys($("reading").dataset))delete $("reading").dataset[k];$("reading").value="Выбери точку на карте.";$("detail").textContent="";replan()};
const pos=e=>{const b=cv.getBoundingClientRect();return [e.clientX-b.left,e.clientY-b.top]};
cv.addEventListener("wheel",e=>{e.preventDefault();zoom(e.deltaY<0?.8:1.25,...pos(e))},{passive:false});
cv.onpointerdown=e=>{if(e.button!==0||drag)return;const [px,py]=pos(e);drag={id:e.pointerId,px,py,c,moved:false};cv.setPointerCapture(e.pointerId);cv.focus()};
cv.onpointermove=e=>{if(!drag||drag.id!==e.pointerId)return;const [px,py]=pos(e),dx=px-drag.px,dz=py-drag.py;
  if(Math.hypot(dx,dz)>3)drag.moved=true;if(drag.moved){c={...drag.c,x:drag.c.x-dx*drag.c.s,z:drag.c.z-dz*drag.c.s};replan()}};
cv.onpointerup=e=>{if(!drag||drag.id!==e.pointerId)return;const click=!drag.moved;drag=null;cv.releasePointerCapture(e.pointerId);if(click)choose(...pos(e))};
cv.onpointercancel=cv.onlostpointercapture=()=>{drag=null};
cv.onkeydown=e=>{if(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","=","+","-","Enter"].includes(e.key))e.preventDefault();
  ({"ArrowLeft":()=>delta(-1,0),"ArrowRight":()=>delta(1,0),"ArrowUp":()=>delta(0,-1),"ArrowDown":()=>delta(0,1),"+":()=>zoom(.7),"=":()=>zoom(.7),"-":()=>zoom(1/.7),"Enter":()=>choose(w/2,h/2)})[e.key]?.()};
// Optional A10 handoff: only explicit absolute DEV-A03 centimetres. Never assume a live player.
const params=new URLSearchParams(location.search);
if(params.has("x_cm")||params.has("z_cm")){
  try{const fields=[params.get("x_cm"),params.get("z_cm")];
    if(fields.some(v=>!v||!/^[-]?[0-9]{1,14}$/.test(v)))throw Error("Некорректная точка входа");
    const coords=fields.map(BigInt);regionAt(...coords);[c.x,c.z]=coords.map(Number);
  }catch(e){stopped="Некорректные координаты листа";$("rx").value="";$("rz").value=""}
}
if(!stopped)startWorker();new ResizeObserver(resize).observe(cv);resize();
