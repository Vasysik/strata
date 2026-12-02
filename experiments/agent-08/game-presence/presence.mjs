// A08 presence integration. Only a verified A10 runtime supplies manifest and A07 PoseSample.
// No canonical writes, no E1, no durable event send, no external endpoints.
export function installPresence(runtime,world,{network=globalThis.StrataNetwork,loadCodec=globalThis.loadStrataNetworkCodec}={}){
 const by=id=>document.getElementById(id);
 const section=by("tab-network"),hud=by("hud");
 if(!section||!hud||!network||typeof loadCodec!=="function"||location.hostname!=="127.0.0.1"||location.protocol!=="http:")throw Error("Local connected review only");
 if(!runtime.metadata().manifestVerified||runtime.metadata().world!==world)throw Error("A10 verified world required");
 const manifest=runtime.networkManifest();
 if(!(manifest instanceof Uint8Array)||manifest.length!==160)throw Error("Missing verified manifest");
 const add=(tag,text,parent)=>{const el=document.createElement(tag);el.textContent=text;parent.append(el);return el;};
 section.replaceChildren();
 add("h2","Локальная совместная экспедиция",section);
 add("p","Эксперимент C1. При подключении локальные узлы и участники получают вашу позицию и сетевые адреса. Только этот компьютер. Заметки остаются локальными; E1 выключен.",section);
 const join=add("button","Подключиться (локальный тест)",section),leave=add("button","Отключиться",section);
 join.id="a08-join";leave.id="a08-leave";leave.disabled=true;
 const status=add("p","Offline · сеть не запущена",section);status.id="a08-status";status.setAttribute("role","status");
 const peers=add("ul","",section);peers.id="a08-peers";
 const label=add("small","Offline",hud);label.id="a08-hud";label.style.cssText="position:absolute;top:50px;left:16px;pointer-events:none";
 let generation=0,active=false,busy=false,lastTick=null,local=null,error="";
 function disconnect(){
   generation++;active=false;busy=false;network.disconnect();join.disabled=false;leave.disabled=true;lastTick=null;local=null;error="";render();
 }
 function render(){
   const s=active?network.snapshot():{online:false,peers:[]};
   const count=active?s.peers.length:0;
   const boot=Object.values(s.bootstrap??{}).filter(Boolean).length;
   status.textContent=error||(busy?"Проверка C1…":active?(!local?"C1 · войдите в мир для передачи позиции":boot===0?"C1 · поиск локальных узлов":"C1 · узлов: "+boot+" · игроков рядом: "+count)+" · E1 выключен":"Offline · сеть не запущена");
   label.textContent=active?(boot?"C1: "+count+" рядом":"C1: нет узлов"):"Offline";
   peers.replaceChildren();
   for(const p of s.peers){
     const delta=local?Math.hypot(...p.pose.feet.map((v,i)=>Number(v-BigInt(local.feet[i]))))/100:null;
     add("li",p.author.slice(0,8)+" · "+(delta===null?"позиция получена":Math.round(delta)+" м")+" · "+Math.round(p.ageMs/1000)+" с",peers);
   }
 }
 join.onclick=async()=>{
   if(busy||active)return;const g=++generation;busy=true;join.disabled=true;leave.disabled=false;error="";render();
   try{
     const codec=await loadCodec(new URL("./a08-bridge.wasm",import.meta.url));
     if(codec.worldId(manifest)!==world)throw Error("A01 network codec WorldId mismatch");
     const {EventCodec}=await import("../storage/outbox.mjs");
     const proofCodec=await EventCodec.load(new URL("../storage/strata_a09_signed_log.wasm",import.meta.url),manifest,[0n,0n]);
     if(g!==generation)return;
     // Exact same official world; no default fixture, no reviewE1, no event sender.
     const ok=await network.connect({manifest,world,codec,proofCodec,
       endpoints:["http://127.0.0.1:8081","http://127.0.0.1:8082"]});
     if(g!==generation)return;
     if(!ok)throw Error(network.snapshot().status||"C1 startup rejected");
     active=true;busy=false;
   }catch(e){if(g===generation){disconnect();error="Сеть недоступна: "+e.message;}}
   finally{if(g===generation||!active)render();}
 };
 leave.onclick=disconnect;
 const timer=setInterval(render,500);
 window.addEventListener("pagehide",disconnect,{once:true});
 return Object.freeze({
   observe(){
     if(!active)return;
     try{
       const p=runtime.networkPose();
       if(!p||p.tick===lastTick)return;
       if(!network.submitPose(p))throw Error("A07 pose rejected by C1");
       local=p;lastTick=p.tick;
     }catch(e){disconnect();error="C1 остановлен: "+e.message;render();}
   },
   // Presentation-only remote peers. Never change controller state.
   snapshot(){return {active,busy,local,network:active?network.snapshot():null,error};},
   dispose(){clearInterval(timer);disconnect();window.removeEventListener("pagehide",disconnect);}
 });
}
