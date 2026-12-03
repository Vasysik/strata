import { WEST, MESSAGE, matchingHost, verifyWestAtlas } from "./west-source.mjs";
const $=id=>document.getElementById(id);
const local=()=>location.protocol==="http:"&&["127.0.0.1","localhost"].includes(location.hostname);
const eq=(a,b)=>a===b||!!(a&&b&&a.length===b.length&&a.every((v,i)=>v===b[i]));
function pull(name){
 const u=new URL("../../successor-input/"+name,import.meta.url);
 return fetch(u,{redirect:"error",cache:"no-store"}).then(async r=>{
   if(!r.ok||!(+r.headers.get("content-length")>=1&&+r.headers.get("content-length")<=32768))throw Error("Отсутствует исходный файл "+name);
   return new Uint8Array(await r.arrayBuffer());
 });
}
export function attachWest({redraw,recenter}){
 const status=$("west-status"),player=$("west-player"),layer=$("west-layer"),fit=$("west-fit");
 let host=null,pos=null,serial=-1,binding=null,started=false,touch=false,hostFailure="",sourceFailure="",marker=null;
 const extentH=10000;
 const xz=a=>[a[0],a[2]];
 function receive(e){
  const q=e.data;
  if(e.origin!==location.origin||e.source!==window.parent||q?.schema!==MESSAGE||!Number.isSafeInteger(q.idSeq)||q.idSeq<serial)return;
  serial=q.idSeq;host=matchingHost(q.source)?q.source:null;pos=host?q.feet:null;
  if(!host)hostFailure="Игровая сцена не совпала. Позиция и маршрут отключены.";
  else hostFailure="";
  redraw();
 }
 if(local()&&window.parent!==window){
   addEventListener("message",receive);
   window.parent.postMessage({schema:MESSAGE,request:"ready"},location.origin);
 }
 player.onclick=()=>{if(marker)recenter(...xz(marker),52000)};
 fit.onclick=()=>{if(host&&binding)recenter(-96250,40750,54000)};
 layer.onchange=redraw;
 function request(source){
   if(!host||started||!source)return;
   started=true;
   Promise.all([pull("dev-terrain.json"),pull("west-pond.json")]).then(async ([carrierBytes,pondBytes])=>{
     binding=await verifyWestAtlas({carrierBytes,pondBytes,page:{context:source.context,rx:source.rx,rz:source.rz,
       natureSha256:source.nature,waterSha256:source.hydro,sourceBytes:source.raw}});
   }).catch(e=>{sourceFailure=e?.message??"Повреждён исходный лист";binding=null}).finally(redraw);
 }
 function clipRead(x,z){
   if(!host||!binding)return null;
   const t=binding.tiles.find(p=>x>=p.x&&x<p.x+extentH&&z>=p.z&&z<p.z+extentH);if(!t)return null;
   const u=x-t.x,v=z-t.z,s=1000,i=Math.floor(v/s)*11+Math.floor(u/s),a=u%s,b=v%s;
   const h=t.heights,ya=h[i],yb=h[i+1],yc=h[i+11],yd=h[i+12];
   return Math.floor((a+b<=s?ya*(s-a-b)+yb*a+yc*b:yb*(s-b)+yc*(s-a)+yd*(a+b-s))/s);
 }
 function render(ctx,project,source){
   request(source);
   const armed=!!(host&&binding),fresh=armed?binding.playerAt(host,pos):null;
   if(!touch&&fresh){touch=true;recenter(...xz(fresh),74000)}
   if(!eq(fresh,marker)){
     if(fresh){player.dataset.feet=fresh.join(",");player.title=fresh.join(" / ")+" см XYZ"}
     else {delete player.dataset.feet;player.removeAttribute("title")}
   }
   marker=fresh;player.disabled=!marker;fit.disabled=!armed;const failure=hostFailure||sourceFailure;status.dataset.state=armed?"verified":failure?"rejected":"unverified";
   status.textContent=failure||(!host?"Нет сверенной связи с AGP1.":!armed?"Сверяю рельеф, берег и координаты AGP1…":
      marker?"Белая метка: позиция при открытии карты.":"Позиция не показана: вне сверенного покрытия или игра ещё не началась.");
   if(!armed)return;
   if(layer.checked){
     ctx.save();ctx.fillStyle="#ece7bc33";ctx.strokeStyle="#f1eed2aa";ctx.lineWidth=1;
     for(const t of binding.tiles){const [x,z]=project(t.x,t.z),[ex,ez]=project(t.x+extentH,t.z+extentH);
       ctx.fillRect(x,z,ex-x,ez-z);ctx.strokeRect(x,z,ex-x,ez-z)}
     function line(path,color,width,dots=[]){
      ctx.beginPath();path.map(p=>project(...p)).forEach(([x,z],i)=>i?ctx.lineTo(x,z):ctx.moveTo(x,z));
      ctx.lineWidth=width;ctx.strokeStyle=color;ctx.setLineDash(dots);ctx.lineJoin="round";ctx.lineCap="round";ctx.stroke();ctx.setLineDash([]);
     }
     line(binding.route,"#302a25",5);line(binding.route,"#eeae58",3,[6,4]);
     line(binding.skyline,"#253d40",5);line(binding.skyline,"#9fe2db",3);
     function label(p,name,color,xoff,yoff){const [x,z]=project(...p);ctx.font="600 12px system-ui";ctx.strokeStyle="#2d342e";ctx.lineWidth=3.5;
       ctx.strokeText(name,x+xoff,z+yoff);ctx.fillStyle=color;ctx.fillText(name,x+xoff,z+yoff)}
     label(binding.route[0],"Башня","#ffe6b7",10,18);label(binding.skyline[1],"Обзор пруда","#d1f6ef",10,-5);
     ctx.restore();
   }
   if(marker){
     const [x,z]=project(...xz(marker));ctx.save();
     ctx.beginPath();ctx.arc(x,z,6,0,Math.PI*2);ctx.fillStyle="#fafff9";ctx.fill();
     ctx.strokeStyle="#233d38";ctx.lineWidth=2;ctx.stroke();ctx.restore();
   }
 }
 return {render,clipRead};
}

