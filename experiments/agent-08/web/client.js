"use strict";
const $=id=>document.getElementById(id);
// Game atlas may also be named #map; only the legacy canvas activates lab input/render.
const labMap=$("map") instanceof HTMLCanvasElement ? $("map") : null;
const hex=n=>Array.from(crypto.getRandomValues(new Uint8Array(n)),x=>x.toString(16).padStart(2,"0")).join("");
const valid=(s,n)=>typeof s==="string"&&s.length===n&&/^[0-9a-f]+$/.test(s);
const MAX=8, LIMIT=1_000_000;
const nowMs=()=>performance.now();

// C1 transport adapter. Manifest fixture copied verbatim from A01 golden vectors;
// production canonical generation remains owned by A01.
const C1_MANIFEST="535452415441433101000000010000007374726174612d6465762d6130310000000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1fed1c605dc5769e8bf31d0e4cf62e4b590b481d6e4b980c1360a246f43a0343f17a4dd333a60f1d63df18ca6740ad379e3fad28f298b65dbd4b4a6127de64df6b0010a5d4e80000008096980000000000801a0600102700006400000001000000";
const C1_WORLD="921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e";
const bytes=s=>Uint8Array.from(s.match(/../g)||[],x=>parseInt(x,16));
const toHex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
const eq=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
const cat=(...xs)=>{const a=new Uint8Array(xs.reduce((n,x)=>n+x.length,0));let o=0;for(const x of xs){a.set(x,o);o+=x.length;}return a;};
const ascii=s=>new TextEncoder().encode(s);
const le16=n=>{const b=new Uint8Array(2);new DataView(b.buffer).setUint16(0,n,true);return b;};
const domain=s=>ascii(s+"\0");
async function worldOf(manifest){return toHex(new Uint8Array(await crypto.subtle.digest("SHA-256",cat(domain("STRATA/world/C1"),manifest))));}
const sizes={1:164,2:32,3:64,4:141,6:8,7:8};
const validSize=(kind,len)=>kind===5?len>=232&&len<=1512:kind>=8&&kind<=12?!!globalThis.StrataE1?.sizeAllowed(kind,len):sizes[kind]===len;
const e1Allowed=(s,p,kind)=>kind<8||!!(s.reviewE1&&p.e1&&p.hello);
function frame(s,p,kind,payload){
  if(!validSize(kind,payload.length)||!e1Allowed(s,p,kind))throw Error("unsupported C1 kind/length");
  const b=new Uint8Array(104+payload.length),d=new DataView(b.buffer);
  b.set(ascii("STRF"));d.setUint16(4,1,true);d.setUint16(8,kind,true);d.setUint32(12,payload.length,true);
  b.set(bytes(s.world),16);b.set(s.key,48);b.set(p.localNonce,80);
  const channel=kind===4?"txPose":"txControl";
  if(p[channel]>0xffffffffffffffffn)throw Error("sequence exhausted");
  d.setBigUint64(96,p[channel]++,true);b.set(payload,104);return b;
}
function decode(s,p,raw,pose){
  if(!(raw instanceof ArrayBuffer)||raw.byteLength<104||raw.byteLength>104+65536)throw Error("bad frame size");
  const b=new Uint8Array(raw),d=new DataView(raw),kind=d.getUint16(8,true),length=d.getUint32(12,true);
  if(!eq(b.subarray(0,4),ascii("STRF"))||d.getUint16(4,true)!==1||d.getUint16(6,true)!==0||d.getUint16(10,true)!==0||!validSize(kind,length)||b.length!==104+length||(kind===4)!==pose)throw Error("bad C1 header");
  if(!e1Allowed(s,p,kind))throw Error("E1 not negotiated");
  if(!eq(b.subarray(16,48),bytes(s.world)))throw Error("world mismatch");
  const nonce=b.slice(80,96);
  if(nonce.every(x=>x===0)||p.remoteNonce&&!eq(p.remoteNonce,nonce)||!p.remoteNonce&&kind!==1)throw Error("session mismatch");
  const key=b.slice(48,80);
  if(p.key&&!eq(p.key,key))throw Error("peer key changed");
  const seq=d.getBigUint64(96,true),space=pose?"rxPose":"rxControl";
  if(seq<=p[space])return null;
  if(!pose&&p.rxControl===-1n&&seq>1n)throw Error("initial control sequence");
  return {kind,key,nonce,seq,space,payload:b.slice(104)};
}
function proofBody(s,p,challenge,local){
  const first=local?s.key:p.key,second=local?p.key:s.key;
  return cat(domain("STRATA/session-proof/C1"),bytes(s.world),le16(1),le16(0),first,second,local?p.localNonce:p.remoteNonce,local?p.remoteNonce:p.localNonce,challenge);
}
function poseRecord(s,p){
  if(s.game){if(!s.sample)return null;return s.adapter.encodePose(s.manifest,s.key,p.localNonce,p.txPose,s.sample);}
  const b=new Uint8Array(141),d=new DataView(b.buffer);
  d.setUint16(0,1,true);b.set(bytes(s.world),2);b.set(s.key,34);b.set(p.localNonce,66);
  d.setBigUint64(82,p.txPose,true);d.setBigUint64(90,BigInt(Math.floor((performance.now()-s.started)*.06)),true);
  d.setBigInt64(98,BigInt(pos[0])*100n,true);d.setBigInt64(114,BigInt(pos[1])*100n,true);
  return b; // diagnostic map: y=0, angles=0, velocity=0, stand.
}
function readPose(s,p,m){
  const b=m.payload,d=new DataView(b.buffer);
  if(s.adapter&&!s.adapter.validatePose(s.manifest,b))throw Error("canonical pose rejected");
  if(d.getUint16(0,true)!==1||!eq(b.subarray(2,34),bytes(s.world))||!eq(b.subarray(34,66),p.key)||!eq(b.subarray(66,82),p.remoteNonce)||d.getBigUint64(82,true)!==m.seq||d.getUint16(139,true)!==0||b[138]>2)throw Error("pose binding");
  const yaw=d.getInt16(122,true),pitch=d.getInt16(124,true);
  if(yaw< -18000||yaw>=18000||pitch< -9000||pitch>9000||[126,130,134].some(o=>Math.abs(d.getInt32(o,true))>3000))throw Error("pose range");
  const x=d.getBigInt64(98,true),y=d.getBigInt64(106,true),z=d.getBigInt64(114,true);
  const md=new DataView(s.manifest.buffer),L=md.getBigInt64(128,true),V=md.getBigInt64(136,true);
  if(x< -L||x>=L||z< -L||z>=L||y< -V||y>=V)throw Error("world bounds");
  return {feet:[x,y,z],tick:d.getBigUint64(90,true),yaw,pitch,velocity:[126,130,134].map(o=>d.getInt32(o,true)),stance:b[138],map:[Number(x)/100,Number(z)/100]};
}

let run=null, pos=[0,0], generation=0, startupStatus="Disconnected";
const metrics=()=>({sent:0,received:0,poses:0,rejected:0,rtt:null,rtc:[],rtcUnavailable:[]});
function closePeer(s,id){const p=s.peers.get(id);if(!p)return;s.peers.delete(id);p.e1?.close();p.pc.close();}
function failPeer(s,p,reason){
  if(run!==s||s.peers.get(p.id)!==p)return;
  const attempts=Math.min(6,(s.retry.get(p.id)?.attempts||0)+1);
  if(!s.retry.has(p.id)&&s.retry.size>=128)s.retry.delete(s.retry.keys().next().value);
  s.retry.set(p.id,{attempts,until:performance.now()+Math.min(8000,500*2**attempts)});
  s.error=String(reason);closePeer(s,p.id);
}
function stop(){startupStatus="Disconnected";generation++;if(!run)return;const s=run;run=null;s.abort.abort();for(const id of s.peers.keys())closePeer(s,id);s.auth.dispose();}
// Optional A09 EventCodec proof provider for browsers without Ed25519
// WebCrypto. It signs/verifies the identical C1 transcript, not a bypass.
// A09 owns the WASM dalek implementation; the random ephemeral seed never
// leaves this closure except for the synchronous WASM input mailbox.
async function proofIdentity(config){
  if(!config?.forceWasmProof){
    try{
      const keys=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
      const key=new Uint8Array(await crypto.subtle.exportKey("raw",keys.publicKey));
      if(key.length!==32||keys.privateKey.extractable)throw Error("invalid key properties");
      return {kind:"webcrypto",keys,key,dispose(){},
        sign:async proof=>new Uint8Array(await crypto.subtle.sign("Ed25519",keys.privateKey,proof)),
        verify:async (author,proof,sig)=>crypto.subtle.verify("Ed25519",await crypto.subtle.importKey("raw",author,"Ed25519",false,["verify"]),sig,proof)};
    }catch(error){if(error.name!=="NotSupportedError")throw error;}
  }
  const codec=config?.proofCodec;
  if(!codec||!["publicKey","signSessionProof","verifySessionProof"].every(k=>typeof codec[k]==="function"))throw Error("Ed25519 WebCrypto unsupported: Chromium >=137 or actual A09 WASM proof codec required; authentication is mandatory");
  if(config.reviewE1)throw Error("E1 review receipts require native WebCrypto Ed25519; A09 fallback is C1 proof only");
  const seed=crypto.getRandomValues(new Uint8Array(32));let alive=true;
  try{
    const key=codec.publicKey(seed);
    if(!(key instanceof Uint8Array)||key.length!==32)throw Error("A09 public key invalid");
    return {kind:"a09-wasm",keys:null,key:key.slice(),
      dispose(){alive=false;seed.fill(0);},
      sign:async proof=>{if(!alive)throw Error("proof identity closed");const sig=codec.signSessionProof(seed,proof);if(!(sig instanceof Uint8Array)||sig.length!==64)throw Error("A09 proof signature length");return sig;},
      verify:async (author,proof,sig)=>alive&&codec.verifySessionProof(author,proof,sig)===true};
  }catch(e){seed.fill(0);throw e;}
}
async function start(config=null){
  stop(); const g=generation; startupStatus="Connecting: checking C1 manifest"; let auth=null;
  try{
    if(!isSecureContext||!crypto.subtle)throw Error("WebCrypto requires secure context");
    const manifest=config?new Uint8Array(config.manifest):bytes(C1_MANIFEST);
    const world=config?config.world:$("world").value.trim();
    const adapter=config?.codec||null;
    if(manifest.length!==160||!valid(world,64)||await worldOf(manifest)!==world)throw Error("C1 manifest/world mismatch");
    if(config&&(!adapter||adapter.worldId(manifest)!==world||typeof adapter.encodePose!=="function"||typeof adapter.validatePose!=="function"||typeof adapter.verifyEvent!=="function"))throw Error("Game mode requires canonical A01/A09 codec");
    startupStatus="Connecting: generating Ed25519 key";
    if(!isSecureContext||!crypto.subtle)throw Error("WebCrypto requires secure context");
    auth=await proofIdentity(config);
    let {keys,key}=auth;
    if(g!==generation){auth.dispose();return false;}
    const endpoints=[...new Set((config?config.endpoints:["a","b"].map(k=>$(k).value)).map(k=>{const u=new URL(k);if(!["http:","https:"].includes(u.protocol)||u.username||u.password)throw Error("Invalid bootstrap URL");return u.origin;}))];
    if(endpoints.length!==2)throw Error("Two distinct bootstrap origins required");
    const iceServers=config?(config.iceServers||[]):JSON.parse($("ice").value);if(!Array.isArray(iceServers)||iceServers.length>8)throw Error("Invalid ICE array");
    const reviewE1=config?.reviewE1||null;
    if(reviewE1){
      if(!globalThis.StrataE1||!endpoints.every(e=>new URL(e).hostname==="127.0.0.1")||!(reviewE1.operatorGroups instanceof Map)||!reviewE1.storage)throw Error("E1 review requires explicit loopback storage and operator groups");
      if(reviewE1.identity){
        keys=reviewE1.identity;key=new Uint8Array(await crypto.subtle.exportKey("raw",keys.publicKey));
        const probe=crypto.getRandomValues(new Uint8Array(32));
        if(keys.privateKey.extractable||key.length!==32||!await crypto.subtle.verify("Ed25519",keys.publicKey,await crypto.subtle.sign("Ed25519",keys.privateKey,probe),probe))throw Error("E1 review identity mismatch");
        auth={kind:"webcrypto",keys,key,dispose(){},sign:async proof=>new Uint8Array(await crypto.subtle.sign("Ed25519",keys.privateKey,proof)),verify:async (author,proof,sig)=>crypto.subtle.verify("Ed25519",await crypto.subtle.importKey("raw",author,"Ed25519",false,["verify"]),sig,proof)};
      }
    }
    const relay=config?!!config.relayOnly:$("relay").checked;if(relay&&!iceServers.some(x=>[x.urls].flat().some(u=>typeof u==="string"&&/^turns?:/.test(u))))throw Error("TURN-only requires TURN configuration");
    // Session identifiers are deliberately not production identities.
    if(g!==generation){auth.dispose();return false;}
    run={world,manifest,keys,key,auth,adapter,reviewE1,game:!!config,sample:null,onEvent:config?.onEvent,onState:config?.onState,retry:new Map(),id:hex(16),token:hex(32),endpoints,ice:{iceServers,iceTransportPolicy:relay?"relay":"all"},abort:new AbortController(),peers:new Map(),desired:new Set(),online:new Map(),stats:metrics(),lastLease:0,error:"",started:performance.now()};
    tick(run);return true;
  }catch(e){auth?.dispose();if(g===generation){startupStatus="Startup error: "+String(e);console.error(startupStatus);}return false;}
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
    s.stats.sent+=new TextEncoder().encode(payload).length;s.stats.received+=new TextEncoder().encode(t).length;return t;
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
function send(s,p,ch,kind,payload){
  if(kind>=8&&(!e1Allowed(s,p,kind)||!ch||ch.bufferedAmount+payload.length+104>131072))return false;
  if(p[kind===4?"txPose":"txControl"]>0xffffffffffffffffn){failPeer(s,p,"sequence exhausted");return false;}
  if(!ch||ch.readyState!=="open"||ch.bufferedAmount>(kind>=8?131072:4096))return false;
  try{const b=frame(s,p,kind,payload);ch.send(b);s.stats.sent+=b.length;return true;}catch{return false;}
}
function authenticated(s,p){
  p.hello=Boolean(p.verified&&p.proofSent);
  if(p.hello&&s.reviewE1&&p.capability===1&&!p.e1){
    const L=new DataView(s.manifest.buffer).getBigInt64(128,true);
    p.e1=new StrataE1.Session({
      storage:s.reviewE1.storage,world:s.world,localKey:toHex(s.key),remoteKey:toHex(p.key),
      localNonce:toHex(p.localNonce),remoteNonce:toHex(p.remoteNonce),privateKey:s.keys.privateKey,
      operatorGroups:s.reviewE1.operatorGroups,
      scopeValid:r=>r.length===2&&r.every(v=>typeof v==="bigint"&&v*400000n<L&&(v+1n)*400000n> -L),
      send:(kind,data)=>send(s,p,p.control,kind,data),
      onReceipt:receipt=>s.reviewE1.onReceipt?.(p.id,receipt),
      onState:(state,region)=>s.reviewE1.onState?.(p.id,state,region)
    });
  }
}
async function receive(s,p,ch,pose,raw){
  if(run!==s||s.peers.get(p.id)!==p)return;
  const now=performance.now();
  if(now-p.rateAt>=1000){p.rateAt=now;p.rate=0;p.poseRate=0;}
  if(++p.rate>40||(pose&&++p.poseRate>20))throw Error("rate exceeded");
  if(pose&&!p.hello)return;
  const m=decode(s,p,raw,pose);if(!m)return;
  s.stats.received+=raw.byteLength;
  if(m.kind===1){
    if(p.key||!eq(m.payload.subarray(0,160),s.manifest))throw Error("invalid hello");
    p.capability=new DataView(m.payload.buffer,m.payload.byteOffset,m.payload.byteLength).getUint32(160,true);
    if(p.capability&~1)throw Error("unsupported capability");
    p.key=m.key;p.remoteNonce=m.nonce;
    p.challenge=crypto.getRandomValues(new Uint8Array(32));p.challengeAt=now;
    if(!send(s,p,ch,2,p.challenge))throw Error("challenge send");
  }else if(m.kind===2){
    if(!p.key||p.proofSent)throw Error("unexpected challenge");
    const sig=await s.auth.sign(proofBody(s,p,m.payload,true));
    if(!send(s,p,ch,3,sig))throw Error("proof send");
    p.proofSent=true;authenticated(s,p);
  }else if(m.kind===3){
    if(!p.challenge||now-p.challengeAt>30000||p.verified)throw Error("expired/replayed challenge");
    const challenge=p.challenge;p.challenge=null;
    if(!await s.auth.verify(p.key,proofBody(s,p,challenge,false),m.payload))throw Error("bad signature");
    p.verified=true;authenticated(s,p);
  }else{
    if(!p.hello){if(pose)return;throw Error("not authenticated");}
    if(m.kind>=8){await p.e1.receive(m.kind,m.payload);}
    else if(m.kind===6)send(s,p,ch,7,m.payload);
    else if(m.kind===7&&p.ping&&eq(m.payload,p.ping.nonce)){s.stats.rtt=Math.round(now-p.ping.at);p.ping=null;}
    else if(m.kind===4){
      const sample=readPose(s,p,m);const xy=sample.map;p.sample=sample;p.prev=p.latest||xy;p.latest=xy;p.last=now;s.stats.poses++;
    }else if(m.kind===5){
      if(!s.adapter||typeof s.onEvent!=="function")throw Error("durable events unavailable");
      const verified=s.adapter.verifyEvent(s.manifest,m.payload);
      if(!verified)throw Error("A09 rejected signed event");
      // Receipt is intentionally absent: this is authenticated transport only.
      // A10/A09 must durably admit and handle idempotency before applying.
      await s.onEvent(m.payload.slice(),verified);
    }
  }
  p[m.space]=m.seq;
}
function wire(s,p,ch){
  const pose=ch.label==="pose",control=ch.label==="control";
  if((!pose&&!control)||(pose&&(ch.ordered||ch.maxRetransmits!==0))||(control&&(!ch.ordered||ch.maxRetransmits!==null||ch.maxPacketLifeTime!==null))||p[ch.label]){ch.close();return;}
  p[ch.label]=ch;ch.binaryType="arraybuffer";
  ch.onopen=()=>{if(control&&!send(s,p,ch,1,cat(s.manifest,Uint8Array.of(s.reviewE1?1:0,0,0,0))))closePeer(s,p.id);};
  ch.onmessage=e=>{
    if(run!==s||s.peers.get(p.id)!==p)return;
    const reject=err=>{s.stats.rejected++;s.error=String(err);if(s.peers.get(p.id)===p)closePeer(s,p.id);};
    if(pose){void receive(s,p,ch,true,e.data).catch(reject);return;}
    const n=e.data instanceof ArrayBuffer?e.data.byteLength:65537;
    if(++p.pending>16||p.pendingBytes+n>131072){reject(Error("control queue cap"));return;}
    p.pendingBytes+=n;
    p.chain=p.chain.then(()=>receive(s,p,ch,false,e.data)).catch(reject).finally(()=>{p.pending--;p.pendingBytes-=n;});
  };
  ch.onclose=()=>{if(run===s&&s.peers.get(p.id)===p)closePeer(s,p.id);};
}
function peer(s,id,tx,initiator){
  if(s.peers.size>=MAX||s.peers.has(id)||!s.desired.has(id))return null;
  const retry=s.retry.get(id);
  const turn=s.ice.iceServers.some(x=>[x.urls].flat().some(u=>typeof u==="string"&&/^turns?:/.test(u)));
  const policy=s.ice.iceTransportPolicy==="relay"||(retry?.attempts&&turn)?"relay":"all";
  const pc=new RTCPeerConnection({...s.ice,iceTransportPolicy:policy});
  const p={id,tx,pc,policy,created:performance.now(),hello:false,verified:false,proofSent:false,localNonce:crypto.getRandomValues(new Uint8Array(16)),remoteNonce:null,txControl:0n,txPose:0n,rxControl:-1n,rxPose:-1n,pending:0,pendingBytes:0,chain:Promise.resolve(),last:0,rateAt:performance.now(),rate:0,poseRate:0,ping:null,prev:null,latest:null};
  s.peers.set(id,p);
  pc.onconnectionstatechange=()=>{if(s.peers.get(id)===p&&pc.connectionState==="failed")failPeer(s,p,"ICE failed");};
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
  }catch(e){failPeer(s,p,e);}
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
    // Never advertise synthetic origin before the first actual controller pose.
    if(s.game&&!s.sample)return;
    if(performance.now()-s.lastLease>1000||!s.lastLease){
      const results=await Promise.allSettled(s.endpoints.map(e=>request(s,e,"/lease",s.game&&s.sample?s.sample.feet.filter((_,i)=>i!==1).map(x=>Math.floor(Number(x)/100)):pos)));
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
      if((!p.hello&&now-p.created>35000)||(p.hello&&now-(p.last||p.created)>5000)||p.pc.connectionState==="failed")failPeer(s,p,"peer expired or ICE failed");
    }
    for(const id of s.desired)if(s.id<id&&!s.peers.has(id)&&now>=(s.retry.get(id)?.until||0)){
      const p=peer(s,id,hex(16),true);if(p)void negotiate(s,p,"offer");
    }
  }catch(e){s.error=String(e);}
  finally{if(run===s)setTimeout(()=>tick(s),250);}
}
setInterval(()=>{
  const s=run;if(!s)return;
  for(const p of s.peers.values()){
    if(!p.hello)continue;
    if(s.game&&(!s.sample||nowMs()-s.sampleAt>1000))continue;
    try{const record=poseRecord(s,p);if(record)send(s,p,p.pose,4,record);}catch(e){s.error=String(e);}
    const now=performance.now();
    if(!p.ping||now-p.ping.at>3000){
      const nonce=crypto.getRandomValues(new Uint8Array(8));if(send(s,p,p.control,6,nonce))p.ping={nonce,at:now};
    }
  }
},200);
// Select only explicitly chosen pairs; Firefox 141 exposes candidate-pair.selected.
// Never infer selection from positive bytes, nomination or candidate type.
function selectedIcePair(stats){
  const standard=new Map(),legacy=new Map();
  for(const row of stats.values()){
    if(row.type==="transport"&&row.selectedCandidatePairId){
      const pair=stats.get(row.selectedCandidatePairId);
      if(pair?.type==="candidate-pair")standard.set(pair.id,pair);
    }
    if(row.type==="candidate-pair"&&row.selected===true)legacy.set(row.id,row);
  }
  if(standard.size===1)return {pair:standard.values().next().value,selection:"transport"};
  if(standard.size===0&&legacy.size===1)return {pair:legacy.values().next().value,selection:"firefox-selected"};
  return null;
}
// Collect actual selected ICE candidate-pair counters, without candidate IPs.
let collecting=false;
setInterval(async()=>{
  const s=run;if(!s||collecting)return;collecting=true;
  try{
    const rows=[],unavailable=[];
    for(const p of s.peers.values()){
      if(!p.hello)continue;
      try{
        const stats=await p.pc.getStats();
        const chosen=selectedIcePair(stats);
        if(!chosen){
          const entries=[...stats.values()];
          unavailable.push({peer:p.id,transports:entries.filter(v=>v.type==="transport").length,
            candidatePairs:entries.filter(v=>v.type==="candidate-pair").map(v=>({selected:v.selected===true,nominated:v.nominated===true,state:v.state??null})).slice(0,16)});
          continue;
        }
        const {pair,selection}=chosen;
        rows.push({peer:p.id,policy:p.policy,selection,localType:stats.get(pair.localCandidateId)?.candidateType||null,remoteType:stats.get(pair.remoteCandidateId)?.candidateType||null,
          bytesSent:pair.bytesSent??null,bytesReceived:pair.bytesReceived??null,rttMs:typeof pair.currentRoundTripTime==="number"?Math.round(pair.currentRoundTripTime*1000):null});
      }catch{}
    }
    if(run===s){s.stats.rtc=rows;s.stats.rtcUnavailable=unavailable;}
  }finally{collecting=false;}
},1000);
function move(x,z){pos=[Math.max(-LIMIT,Math.min(LIMIT,Math.round(x))),Math.max(-LIMIT,Math.min(LIMIT,Math.round(z)))];}
if(labMap)document.addEventListener("keydown",e=>{
  if(["INPUT","TEXTAREA"].includes(e.target.tagName))return;
  const d={ArrowLeft:[-8,0],ArrowRight:[8,0],ArrowUp:[0,-8],ArrowDown:[0,8]}[e.key];if(d){e.preventDefault();move(pos[0]+d[0],pos[1]+d[1]);}
});
if(labMap)labMap.onclick=e=>{const r=e.target.getBoundingClientRect();move(pos[0]+(e.clientX-r.left)*640/r.width-320,pos[1]+(e.clientY-r.top)*320/r.height-160);};
if($("start"))$("start").onclick=()=>void start();if($("stop"))$("stop").onclick=stop;
function render(){
  const s=run,c=labMap.getContext("2d");c.fillStyle="#333";c.fillRect(0,0,640,320);
  c.strokeStyle="#555";for(let x=320-pos[0]%64;x<640;x+=64){c.beginPath();c.moveTo(x,0);c.lineTo(x,320);c.stroke();}
  for(let z=160-pos[1]%64;z<320;z+=64){c.beginPath();c.moveTo(0,z);c.lineTo(640,z);c.stroke();}
  function dot(x,z,color){c.fillStyle=color;c.fillRect(316+x-pos[0],156+z-pos[1],8,8);}
  dot(...pos,"#fff");
  let active=0,now=performance.now();
  if(s)for(const p of s.peers.values()){
    if(!p.hello||!p.latest||now-p.last>5000)continue;
    const t=Math.min(1,(now-p.last)/200);dot(p.prev[0]+(p.latest[0]-p.prev[0])*t,p.prev[1]+(p.latest[1]-p.prev[1])*t,"#77bb99");active++;
  }
  $("status").textContent=s?JSON.stringify({id:s.id,world:s.world,pos,bootstrap:Object.fromEntries(s.online),neighbors:s.desired.size,connections:s.peers.size,active,authenticated:[...s.peers.values()].filter(p=>p.hello).length,retries:s.retry.size,protocol:"C1 binary RTC / experimental HTTP discovery",proofProvider:s.auth.kind,metrics:s.stats,error:s.error},null,2):startupStatus;
  requestAnimationFrame(render);
}
if(labMap)render();

// Browser integration boundary: no DOM requirement in game mode.
// Offline play requires no call to connect. No secrets or peer IPs in snapshot.
window.StrataNetwork=Object.freeze({
  connect:config=>start(config),
  disconnect:stop,
  submitPose(sample){
    const s=run;if(!s||!s.game)return false;
    try{
      const integer=v=>typeof v==="bigint"?v:(Number.isSafeInteger(v)?BigInt(v):(()=>{throw Error("integer required")})());
      const feet=Array.from(sample.feet,integer),tick=integer(sample.tick),velocity=Array.from(sample.velocity);
      if(feet.length!==3||velocity.length!==3||tick<0n||tick>0xffffffffffffffffn||!velocity.every(v=>Number.isInteger(v)&&Math.abs(v)<=3000)||!Number.isInteger(sample.yaw)||sample.yaw< -18000||sample.yaw>=18000||!Number.isInteger(sample.pitch)||sample.pitch< -9000||sample.pitch>9000||![0,1,2].includes(sample.stance))return false;
      const d=new DataView(s.manifest.buffer),L=d.getBigInt64(128,true),V=d.getBigInt64(136,true);
      if(feet[0]< -L||feet[0]>=L||feet[2]< -L||feet[2]>=L||feet[1]< -V||feet[1]>=V)return false;
      // Discovery adapter still has finite +/-1e6 meter experimental range.
      if(feet[0]< -100000000n||feet[0]>100000000n||feet[2]< -100000000n||feet[2]>100000000n)return false;
      if(s.sample&&tick<s.sample.tick)return false;
      s.sample={feet,tick,velocity,yaw:sample.yaw,pitch:sample.pitch,stance:sample.stance};s.sampleAt=nowMs();return true;
    }catch{return false;}
  },
  snapshot(){
    const s=run;
    if(!s)return {online:false,status:startupStatus,peers:[]};
    return {online:true,world:s.world,registration:s.id,proofProvider:s.auth.kind,bootstrap:Object.fromEntries(s.online),
      peers:[...s.peers.values()].filter(p=>p.hello&&p.sample&&nowMs()-p.last<5000).map(p=>({id:p.id,author:toHex(p.key),session:toHex(p.remoteNonce),pose:{...p.sample,feet:[...p.sample.feet],velocity:[...p.sample.velocity],map:[...p.sample.map]},ageMs:Math.round(nowMs()-p.last)})),
      authenticated:[...s.peers.values()].filter(p=>p.hello).length,e1Peers:[...s.peers.values()].filter(p=>p.e1).length,metrics:JSON.parse(JSON.stringify(s.stats)),error:s.error};
  },
  async syncRegionForReview(peerId,region){
    const s=run,p=s?.peers.get(peerId);
    if(!s?.reviewE1||!p?.hello||!p.e1)return false;
    await p.e1.pull(region);return true;
  },
  sendEvent(peerId,frameBytes){
    const s=run,p=s?.peers.get(peerId);
    if(!s?.adapter||!p?.hello||!(frameBytes instanceof Uint8Array)||!validSize(5,frameBytes.length))return false;
    if(!s.adapter.verifyEvent(s.manifest,frameBytes))return false;
    return send(s,p,p.control,5,frameBytes); // queued, NOT durable ACK
  }
});
