"use strict";
const $=id=>document.getElementById(id);
const hex=n=>Array.from(crypto.getRandomValues(new Uint8Array(n)),x=>x.toString(16).padStart(2,"0")).join("");
const valid=(s,n)=>typeof s==="string"&&s.length===n&&/^[0-9a-f]+$/.test(s);
const MAX=8, FRAME=512, LIMIT=1_000_000;
const bounded=n=>Number.isSafeInteger(n)&&Math.abs(n)<=LIMIT;
let run=null, pos=[0,0], seq=0;
const metrics=()=>({sent:0,received:0,poses:0,rejected:0,rtt:null});
function closePeer(s,id){const p=s.peers.get(id);if(!p)return;s.peers.delete(id);p.pc.close();}
function stop(){if(!run)return;const s=run;run=null;s.abort.abort();for(const id of s.peers.keys())closePeer(s,id);}
function start(){
  stop();
  try{
    const world=$("world").value.trim();if(!valid(world,64))throw Error("World must be 64 hex digits");
    const endpoints=[...new Set(["a","b"].map(k=>new URL($(k).value).origin))];
    if(endpoints.length!==2)throw Error("Two distinct bootstrap origins required");
    const iceServers=JSON.parse($("ice").value);if(!Array.isArray(iceServers)||iceServers.length>8)throw Error("Invalid ICE array");
    const relay=$("relay").checked;if(relay&&!iceServers.some(x=>[x.urls].flat().some(u=>typeof u==="string"&&/^turns?:/.test(u))))throw Error("TURN-only requires TURN configuration");
    // Session identifiers are deliberately not production identities.
    run={world,id:hex(16),token:hex(32),endpoints,ice:{iceServers,iceTransportPolicy:relay?"relay":"all"},abort:new AbortController(),peers:new Map(),desired:new Set(),online:new Map(),stats:metrics(),lastLease:0,error:"",started:performance.now()};
    tick(run);
  }catch(e){$("status").textContent=String(e);}
}
async function request(s,url,route,tail=[]){
  const payload=["a08-v1",s.world,s.id,s.token,...tail].join("\t");
  if(payload.length>32768)throw Error("signaling frame too large");
  const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),1500);
  const cancel=()=>ctrl.abort();s.abort.signal.addEventListener("abort",cancel,{once:true});
  try{
    if(s.abort.signal.aborted)throw Error("disconnected");
    const r=await fetch(url+route,{method:"POST",body:payload,signal:ctrl.signal,credentials:"omit",cache:"no-store"});
    if(!r.ok)throw Error("HTTP "+r.status);
    const t=await r.text();if(t.length>32768)throw Error("oversize response");
    s.stats.sent+=payload.length;s.stats.received+=t.length;return t;
  }finally{clearTimeout(timer);s.abort.signal.removeEventListener("abort",cancel);}
}
async function sendSignal(s,p,kind){
  const desc=p.pc.localDescription;if(!desc)throw Error("no local description");
  const payload=btoa(desc.sdp);
  const results=await Promise.allSettled(s.endpoints.map(e=>request(s,e,"/signal",[p.id,kind,p.tx,payload])));
  if(!results.some(r=>r.status==="fulfilled"))throw Error("no shared signaling node");
}
function gather(pc){
  if(pc.iceGatheringState==="complete")return Promise.resolve();
  return new Promise((resolve,reject)=>{
    const done=()=>{clearTimeout(timer);pc.removeEventListener("icegatheringstatechange",change);};
    const change=()=>{if(pc.iceGatheringState==="complete"){done();resolve();}};
    const timer=setTimeout(()=>{done();reject(Error("ICE gathering timeout"));},8000);
    pc.addEventListener("icegatheringstatechange",change);change();
  });
}
function send(s,ch,msg){
  if(!ch||ch.readyState!=="open"||ch.bufferedAmount>4096)return false;
  const frame=JSON.stringify(msg);if(frame.length>FRAME)return false;
  try{ch.send(frame);s.stats.sent+=frame.length;return true;}catch{return false;}
}
function wire(s,p,ch){
  const pose=ch.label==="pose",control=ch.label==="control";
  if((!pose&&!control)||(pose&&(ch.ordered||ch.maxRetransmits!==0))||(control&&(!ch.ordered||ch.maxRetransmits!==null||ch.maxPacketLifeTime!==null))||p[ch.label]){ch.close();return;}
  p[ch.label]=ch;
  ch.onopen=()=>{if(control)send(s,ch,{v:1,type:"hello",world:s.world,from:s.id});};
  ch.onmessage=e=>{
    if(run!==s||s.peers.get(p.id)!==p)return;
    const now=performance.now();
    if(now-p.rateAt>=1000){p.rateAt=now;p.rate=0;}
    if(++p.rate>40||typeof e.data!=="string"||e.data.length>FRAME){s.stats.rejected++;closePeer(s,p.id);return;}
    s.stats.received+=e.data.length;
    try{
      const m=JSON.parse(e.data);if(m.v!==1||m.world!==s.world||m.from!==p.id)throw Error("handshake");
      if(control&&m.type==="hello"){p.hello=true;return;}
      if(!p.hello)throw Error("no hello");
      if(control&&m.type==="ping"&&valid(m.nonce,16)){send(s,ch,{v:1,type:"pong",world:s.world,from:s.id,nonce:m.nonce});return;}
      if(control&&m.type==="pong"&&p.ping&&m.nonce===p.ping.nonce){s.stats.rtt=Math.round(now-p.ping.at);p.ping=null;return;}
      if(pose&&m.type==="pose"&&bounded(m.x)&&bounded(m.z)&&Number.isSafeInteger(m.seq)&&m.seq>=0){
        if(m.seq<=p.seq)return;
        p.seq=m.seq;p.prev=p.latest||[m.x,m.z];p.latest=[m.x,m.z];p.last=now;s.stats.poses++;return;
      }
      throw Error("invalid message");
    }catch{s.stats.rejected++;}
  };
  ch.onclose=()=>{if(run===s&&s.peers.get(p.id)===p)closePeer(s,p.id);};
}
function peer(s,id,tx,initiator){
  if(s.peers.size>=MAX||s.peers.has(id)||!s.desired.has(id))return null;
  const pc=new RTCPeerConnection(s.ice);
  const p={id,tx,pc,created:performance.now(),hello:false,seq:-1,last:0,rateAt:performance.now(),rate:0,ping:null,prev:null,latest:null};
  s.peers.set(id,p);
  pc.onconnectionstatechange=()=>{if(s.peers.get(id)===p&&["failed","closed"].includes(pc.connectionState))closePeer(s,id);};
  pc.ondatachannel=e=>wire(s,p,e.channel);
  if(initiator){wire(s,p,pc.createDataChannel("control",{ordered:true}));wire(s,p,pc.createDataChannel("pose",{ordered:false,maxRetransmits:0}));}
  return p;
}
async function negotiate(s,p,kind,sdp){
  try{
    if(kind==="offer"){await p.pc.setLocalDescription(await p.pc.createOffer());}
    else{await p.pc.setRemoteDescription({type:"offer",sdp});await p.pc.setLocalDescription(await p.pc.createAnswer());}
    await gather(p.pc);
    if(run!==s||s.peers.get(p.id)!==p)return;
    await sendSignal(s,p,kind);
  }catch(e){s.error=String(e);if(s.peers.get(p.id)===p)closePeer(s,p.id);}
}
async function incoming(s,t){
  if(!t)return;
  const [id,kind,tx,encoded,...rest]=t.split("\t");
  if(rest.length||!valid(id,32)||!valid(tx,32)||!s.desired.has(id)||!encoded||encoded.length>32000)return;
  try{
    const sdp=atob(encoded);
    if(kind==="offer"&&id<s.id){
      const old=s.peers.get(id);if(old&&old.tx===tx)return;
      if(old)closePeer(s,id);
      const p=peer(s,id,tx,false);if(p)void negotiate(s,p,"answer",sdp);
    }else if(kind==="answer"&&s.id<id){
      const p=s.peers.get(id);
      if(p&&p.tx===tx&&!p.answer){p.answer=true;await p.pc.setRemoteDescription({type:"answer",sdp});}
    }
  }catch(e){s.error=String(e);closePeer(s,id);}
}
async function tick(s){
  if(run!==s)return;
  try{
    if(performance.now()-s.lastLease>1000||!s.lastLease){
      const results=await Promise.allSettled(s.endpoints.map(e=>request(s,e,"/lease",pos)));
      if(run!==s)return;
      const desired=new Set();
      results.forEach((r,i)=>{
        s.online.set(s.endpoints[i],r.status==="fulfilled");
        if(r.status==="fulfilled")for(const id of r.value.split("\n"))if(valid(id,32)&&id!==s.id)desired.add(id);
      });
      if(results.some(r=>r.status==="fulfilled")){
        s.desired=new Set([...desired].sort((a,b)=>Number(s.peers.has(b))-Number(s.peers.has(a))||a.localeCompare(b)).slice(0,MAX));
        for(const id of s.peers.keys())if(!s.desired.has(id))closePeer(s,id);
      }
      s.lastLease=performance.now();
    }
    const results=await Promise.allSettled(s.endpoints.map(e=>request(s,e,"/poll")));
    if(run!==s)return;
    for(const r of results)if(r.status==="fulfilled")await incoming(s,r.value);
    const now=performance.now();
    for(const [id,p] of s.peers){
      if((!p.hello&&now-p.created>20000)||(p.hello&&now-(p.last||p.created)>5000)||p.pc.connectionState==="failed")closePeer(s,id);
    }
    for(const id of s.desired)if(s.id<id&&!s.peers.has(id)){
      const p=peer(s,id,hex(16),true);if(p)void negotiate(s,p,"offer");
    }
  }catch(e){s.error=String(e);}
  finally{if(run===s)setTimeout(()=>tick(s),250);}
}
setInterval(()=>{
  const s=run;if(!s)return;
  for(const p of s.peers.values()){
    if(!p.hello)continue;
    send(s,p.pose,{v:1,type:"pose",world:s.world,from:s.id,seq:++seq,x:pos[0],z:pos[1]});
    const now=performance.now();
    if(!p.ping||now-p.ping.at>3000){
      const nonce=hex(8);if(send(s,p.control,{v:1,type:"ping",world:s.world,from:s.id,nonce}))p.ping={nonce,at:now};
    }
  }
},200);
function move(x,z){pos=[Math.max(-LIMIT,Math.min(LIMIT,Math.round(x))),Math.max(-LIMIT,Math.min(LIMIT,Math.round(z)))];}
document.addEventListener("keydown",e=>{
  if(["INPUT","TEXTAREA"].includes(e.target.tagName))return;
  const d={ArrowLeft:[-8,0],ArrowRight:[8,0],ArrowUp:[0,-8],ArrowDown:[0,8]}[e.key];if(d){e.preventDefault();move(pos[0]+d[0],pos[1]+d[1]);}
});
$("map").onclick=e=>{const r=e.target.getBoundingClientRect();move(pos[0]+(e.clientX-r.left)*640/r.width-320,pos[1]+(e.clientY-r.top)*320/r.height-160);};
$("start").onclick=start;$("stop").onclick=stop;
function render(){
  const s=run,c=$("map").getContext("2d");c.fillStyle="#333";c.fillRect(0,0,640,320);
  c.strokeStyle="#555";for(let x=320-pos[0]%64;x<640;x+=64){c.beginPath();c.moveTo(x,0);c.lineTo(x,320);c.stroke();}
  for(let z=160-pos[1]%64;z<320;z+=64){c.beginPath();c.moveTo(0,z);c.lineTo(640,z);c.stroke();}
  function dot(x,z,color){c.fillStyle=color;c.fillRect(316+x-pos[0],156+z-pos[1],8,8);}
  dot(...pos,"#fff");
  let active=0,now=performance.now();
  if(s)for(const p of s.peers.values()){
    if(!p.hello||!p.latest||now-p.last>5000)continue;
    const t=Math.min(1,(now-p.last)/200);dot(p.prev[0]+(p.latest[0]-p.prev[0])*t,p.prev[1]+(p.latest[1]-p.prev[1])*t,"#77bb99");active++;
  }
  $("status").textContent=s?JSON.stringify({id:s.id,world:s.world,pos,bootstrap:Object.fromEntries(s.online),neighbors:s.desired.size,connections:s.peers.size,active,metrics:s.stats,error:s.error},null,2):"Disconnected";
  requestAnimationFrame(render);
}
render();
