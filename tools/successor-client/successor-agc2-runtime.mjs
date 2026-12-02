// AGC2 player uses the common STRATA entry, A02 renderer and actual A07 movement.
import {createRenderer} from './render/renderer.js';
import {projectScene} from './render/records.mjs';
import {cameraFromA07} from './render/camera.mjs';
import {PILOT_CONTEXT,PILOT_WORLD,PILOT_TERRAIN_BODY} from './render/successor-prism-render.mjs';
import {clusterCatalog,expectedClusterGpu,verifyClusterGpuAudit} from './render/successor-agc2-render.mjs';
import {openClusterSource,verifyClusterWindow,agc2Packet,exactRead,CLUSTER_INDEX} from './successor-agc2-source.mjs';
export const AGC2_STAGE='dev-city-successor-agc2';
const ENGINE_SHA='1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118';
const A07_SHA='d81ccd7c2674daa7176e4ae775a4f16f6f4e1a9f69ada999d7e8e6b461551853';
const SPAWN=[-101250,76800,48750],seq=['reserve','prepare','validate','commit','abort','rollback','seal','advance','read'];
const need=(v,m)=>{if(!v)throw Error(m);};
const same=(a,b)=>a.length===b.length&&a.every((v,i)=>Object.is(v,b[i]));
const yaw=a=>(Math.round(a*18000/Math.PI)+18000+36000)%36000-18000;
const pitch=a=>Math.max(-9000,Math.min(9000,Math.round(a*18000/Math.PI)));

export async function makeAgc2Entry({pins,pageURL=location.href,fetchAsset=fetch}){
 const url=new URL(pageURL);
 need(url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname),'AGC2 local DEV only');
 need(pins?.schema==='strata-a10-agc2-player-v1'&&pins.terrainSha256===PILOT_TERRAIN_BODY&&
  pins.indexSha256===CLUSTER_INDEX&&pins.physicsSha256===A07_SHA,'A10 AGC2 source commitments missing');
 const [source,physics,engine]=await Promise.all([
  openClusterSource({baseURL:pageURL,fetchAsset}),
  exactRead(new URL('./successor-input/agc2.wasm',url),16*1024*1024,A07_SHA,{fetchAsset}),
  exactRead(new URL('./render/strata_a02.wasm',url),16*1024*1024,ENGINE_SHA,{fetchAsset})]);
 const scene=Object.freeze({stage:AGC2_STAGE,contextId:PILOT_CONTEXT,sourceWorld:PILOT_WORLD,
  canonicalWorld:false,E1:false,closedDevelopmentPresence:false});
 let opened=false;
 return Object.freeze({scene,showMap:()=>false,async openPrism({canvas}){
  need(!opened,'AGC2 source already bound to player');opened=true;
  return openAgc2City({canvas,source,physics,engine});
 }});
}

// The old player retains all defaults. The separate ensemble profile supplies only its
// authenticated packet/projection and initial human-scale entry. GPU/physics seal stays shared.
export async function openAgc2City({canvas,source,physics,engine,profile=null}){
 const stage=profile?.stage??AGC2_STAGE,namespace=profile?.prefix??'a07_cluster_';
 const initialWest=profile?.startWest??-11,start=profile?.spawnCm??SPAWN;
 const heading=profile?.initialYaw??0;
 const buildInput=profile?.buildInput??(async input=>{
  const body=await verifyClusterWindow(input);
  return {body,catalog:clusterCatalog(body),spec:{successorCluster:input}};
 });
 const packetFor=profile?.packet??agc2Packet,expectGpu=profile?.expectedGpu??expectedClusterGpu;
 const verifyGpu=profile?.verifyGpu??verifyClusterGpuAudit;
 const verifiedAudits=new WeakMap();
 function auditAccepted(window,audit){
  verifyGpu(audit,window.expected,window.catalog);
  if(profile?.createExploration)verifiedAudits.set(window,{revision:window.revision,rawHashes:Object.freeze([...audit.sourceCatalog.rawHashes]),overlays:[...new Set(audit.batches.flatMap(b=>b.sourceOverlaySha256?[b.sourceOverlaySha256]:[]))]});
 }
 const [{instance:{exports:w}},{instance:{exports:a02}}]=await Promise.all([
  WebAssembly.instantiate(physics,{}),WebAssembly.instantiate(engine,{})]);
 const fn={};
 for(const n of profile?.unifiedDoors?[...seq,'door_prepare']:seq){fn[n]=w[namespace+n];need(typeof fn[n]==='function','AGC2 missing WASM export '+n);}
 need(w.memory instanceof WebAssembly.Memory,'AGC2 memory expected');
 let active=null,renderer=null,lastRevision=0,lastYaw=yaw(heading),lastPitch=0,lastCrouch=false,paused=true,
  disposed=false,door=null,doorFrozen=false,lastDoor=null,working=null,latest=null,fatal=null,requested=null;
 const lifetime=new AbortController(),transfers=[];
 const call=(n,...a)=>{const s=fn[n](...a);need(s===0,'A07 '+n+' failed ('+s+')');};
 const feet=()=>[0,1,2].map(n=>fn.read(n));
 const pose=()=>[...feet(),fn.read(3),fn.read(5),fn.read(6)];
 const camera=()=>{const p=feet(),eye=[p[0],p[1]+(lastCrouch?1.12:1.63),p[2]];
  return cameraFromA07(PILOT_CONTEXT,[0,0,0],{eye},lastYaw,lastPitch);};
 const noLoss=()=>{need(fn.read(8)===1&&fn.read(6)===0,'AGC2 lost verified physical pose');};
 function preparePhysics(window){
  const packet=packetFor(window.body,window.revision,window.states);
  const ptr=fn.reserve(packet.length);
  need(ptr>0&&ptr+packet.length<=w.memory.buffer.byteLength,'AGC2 exact memory reservation');
  new Uint8Array(w.memory.buffer,ptr,packet.length).set(packet);
  call('prepare');
 }
 async function build(west,{input=null,revision=++lastRevision,states=profile?.states?(active?profile.states(fn.read):profile.initialStates):null}={}){
  const began=performance.now();input??=await source.window(west,{signal:lifetime.signal});
  lifetime.signal.throwIfAborted();
  const {body,catalog,spec}=await buildInput(input,{revision,states});
  const expected=await expectGpu(await projectScene(a02,spec));
  return {west,input,body,revision,catalog,spec,expected,states,sourceProjectionMs:performance.now()-began,signal:lifetime.signal};
 }
 function read(){
  noLoss();need(fn.read(4)===active.revision&&fn.read(9)===active.west,'AGC2 paired revision mismatch');
  const p=feet().map(v=>Math.round(v*100)),tick=fn.read(5);
  need(p.every(Number.isSafeInteger)&&Number.isSafeInteger(tick),'AGC2 finite physical sample');
  return {world:PILOT_CONTEXT,contextId:PILOT_CONTEXT,feet:p,tick,room:null,planHash:null,crossings:[],
   grounded:fn.read(3)===1,material:0,acoustic:{wind:.62,rain:0,hum:0,pan:0,stepHz:null,stepDecayMs:null,rt60Ms:0}};
 }
 function candidateFor(x,moveX){
  if(profile?.candidate)return profile.candidate(active.west,x,moveX);
  if(active.west===-11&&x>-1007)return -10;
  if(active.west===-10&&x<-979)return -11;
  if(active.west===-10&&x>-906)return -9;
  if(active.west===-9&&x<-884)return -10;
  return null;
 }
 function inTransferRange(from,to,x){
  if(profile?.inTransferRange)return profile.inTransferRange(from,to,x);
  if(from===-11&&to===-10)return x>=-997&&x<=-970.5;
  if(from===-10&&to===-11)return x<=-983&&x>=-999.5;
  if(from===-10&&to===-9)return x>=-897&&x<=-880.5;
  if(from===-9&&to===-10)return x<=-886&&x>=-899.5;
  return false;
 }
 function queue(west){
  if(disposed||working||latest||west===null)return;
  requested=west;
  working=(async()=>{
   const next=await build(west);
   lifetime.signal.throwIfAborted();
   const g0=performance.now();
   const prep=await renderer.prepareScene(next.spec,{generation:next.revision,expectedCatalog:next.catalog,
    expectedNearCatalog:next.catalog,signal:lifetime.signal});
   try{
    auditAccepted(next,prep.audit);next.gpuStageMs=performance.now()-g0;
    lifetime.signal.throwIfAborted();
    latest=next;
   }catch(e){try{renderer.abortScene(next.revision);}catch{}throw e;}
  })().catch(e=>{if(!disposed)fatal=e;}).finally(()=>{working=null;requested=null;});
 }
 function tryTransfer(x,moveX){
  const wanted=candidateFor(x,moveX);
  if(latest&&latest.west!==wanted){renderer.abortScene(latest.revision);latest=null;}
  if(!latest){queue(wanted);return;}
  if(!inTransferRange(active.west,latest.west,x))return;
  const next=latest,prior=active,before=pose(),preserved=profile?.streamState?.(fn.read),commitStart=performance.now();
  let physicsPrepared=false,physicsUnsealed=false,gpuUnsealed=false,physicsSealed=false;
  renderer.pause(true);
  try{
   preparePhysics(next);physicsPrepared=true;
   call('validate',next.revision);
   call('commit',next.revision);physicsPrepared=false;physicsUnsealed=true;
   need(same(pose(),before)&&fn.read(4)===prior.revision,'AGC2 provisional state escaped old scope');
   renderer.commitSceneRetainingPrevious(next.revision);gpuUnsealed=true;
   // No await or draw between these seals; the old GPU survives until actual physics seal.
   call('seal',next.revision);physicsSealed=true;physicsUnsealed=false;
   const after=pose();need(same(before,after)&&fn.read(4)===next.revision&&fn.read(9)===next.west,
    'AGC2 seal changed the real pose');
   profile?.assertActive?.(fn.read,next.body,next.states);
   if(preserved)need(same(preserved,profile.streamState(fn.read)),'AGW1 globally latched states or door nonce changed across windows');
   renderer.sealRetainedScene(next.revision);gpuUnsealed=false;
   active=next;
   if(transfers.length===20)transfers.shift();
   transfers.push({from:prior.west,to:next.west,revision:next.revision,exactPose:true,poseBefore:before,poseAfter:after,...(preserved?{latches:preserved,sourceProjectionMs:next.sourceProjectionMs,gpuStageMs:next.gpuStageMs,sealMs:performance.now()-commitStart}:{})});
   latest=null;
   if(!paused)renderer.pause(false);
  }catch(e){
   if(gpuUnsealed&&!physicsSealed)try{renderer.rollbackRetainedScene(next.revision);}catch{}
   else if(!gpuUnsealed)try{renderer.abortScene(next.revision);}catch{}
   if(physicsUnsealed)try{call('rollback',next.revision);}catch{}
   else if(physicsPrepared)try{call('abort',next.revision);}catch{}
   latest=null;fatal=e; // Never resume an unproved pairing after an error.
   throw e;
  }
 }
 let initial=null,pending=false,unsealed=false;
 try{
  initial=await build(initialWest);
  preparePhysics(initial);pending=true;call('validate',initial.revision);
  const engineURL=URL.createObjectURL(new Blob([engine],{type:'application/wasm'}));
  try{
   renderer=await createRenderer(canvas,{wasmUrl:engineURL,scene:initial.spec,startPaused:true,backend:'webgl',landscape:true,
    camera:{worldId:PILOT_CONTEXT,eyeCm:[BigInt(start[0]),BigInt(start[1]+163),BigInt(start[2])],yawCd:lastYaw,pitchCd:0}});
  }finally{URL.revokeObjectURL(engineURL);}
  auditAccepted(initial,await renderer.auditGpu());
  call('commit',initial.revision);pending=false;unsealed=true;
  call('seal',initial.revision);unsealed=false;profile?.assertActive?.(fn.read,initial.body,initial.states);active=initial;
  read();renderer.setCamera(camera());
  function orientedDoor(){
   if(!profile?.unifiedDoors||!active||paused||disposed||fatal||working||doorFrozen)return null;
   const p=feet();p[1]+=lastCrouch?1.12:1.63;
   const a=lastYaw*Math.PI/18000,v=lastPitch*Math.PI/18000;
   const f=[Math.sin(a)*Math.cos(v),Math.sin(v),-Math.cos(a)*Math.cos(v)];
   for(const t of profile.unifiedDoors(active.body,active.states)){
    const dy=Math.max(t.y[0],Math.min(t.y[1],p[1]))-p[1],d=[t.x-p[0],dy,t.z-p[2]],len=Math.hypot(...d);
    if(len>0&&len<=2.5&&f.reduce((sum,x,i)=>sum+d[i]*x,0)>=len*.77){
     const state=fn.read(t.tag===1?22:21);
     if(state===1||state===3)return {...t,state};
    }
   }
   return null;
  }
  if(profile?.unifiedDoors)door=(await import('./west-unified-transaction.mjs')).createUnifiedDoors({
   physics:fn,renderer,active:()=>active,
   replace(next,event){active=next;lastDoor={revision:next.revision,...event};},
   revision:()=>++lastRevision,
   build(prior,revision,tag,desired){
    const states={...prior.states,[tag===1?'heavy':'historic']:desired};return build(prior.west,{input:prior.input,revision,states});
   },
   audit(next,audit,tag,desired){
    auditAccepted(next,audit);const id=profile.doorId(tag),b=audit.batches.filter(b=>b.doorId===id);
    need(b.length===1&&b[0].doorState===(desired===1?'open':'closed')&&b[0].interiorRevision===next.revision,'AGW1 candidate real rendered leaf proof mismatch');
   },
   select(){
    const target=orientedDoor();
    if(target?.state!==1)return null;
    if(latest){renderer.abortScene(latest.revision);latest=null;}
    return target.tag;
   },pauseMotion(){doorFrozen=true},resumeMotion(){doorFrozen=false},
   pauseDraw:()=>renderer.pause(true),resumeDraw(){if(!paused&&!fatal)renderer.pause(false)},
   dispose:()=>disposed,failClosed(e){fatal=e;renderer.pause(true)}
  });

  return {
   metadata(){return {stage,contextId:PILOT_CONTEXT,sourceWorld:PILOT_WORLD,world:PILOT_CONTEXT,
    canonicalWorld:false,manifestVerified:true,planCount:0,rawBuildingCount:initial.body.buildings.length,signedNotesAccepted:false};},
   initialView(){return {yaw:heading,pitch:0};},
   createSuccessorExploration(){
    if(profile?.createExploration)return profile.createExploration(()=>{
     if(!active||disposed||fatal||working||latest)return null;
     const audit=verifiedAudits.get(active);
     if(!audit||fn.read(4)!==audit.revision||fn.read(9)!==active.west||fn.read(8)!==1)return null;
     return {feet:feet().map(v=>Math.round(v*100)),grounded:fn.read(3)===1,recoveries:fn.read(6),
      gpuRevision:audit.revision,physicsRevision:fn.read(4),windowWest:active.west,physicsWasmSha:profile.physicsAuthoritySha256,
      auditedRawHashes:audit.rawHashes,auditedOverlays:audit.overlays,...(profile.assertActive?{variant:fn.read(12),near:fn.read(13)}:{}),contactRawHashes:active.body.buildings.map(p=>p.sourceHash)};
    });
    return {observe(){},history:()=>null,discovered:()=>[],canNote:()=>false,canDiscover:()=>false};
   },
   ...(door?{doorAction(){
    const t=orientedDoor();if(!t)return null;
    return t.state===3?{enabled:false,label:'Отойдите в сторону от двери'}:{enabled:true,label:(fn.read(t.tag===1?12:14)===1?'Закрыть ':'Открыть ')+(t.tag===1?'дверь квартиры':'дверь подъезда')+' (E)'};
   },toggleDoor:()=>door.toggle()}:{}),
   advance(sample){
    if(fatal)throw fatal;
    need(!paused,'AGC2 paused movement');
    lastYaw=yaw(sample.yaw);lastPitch=pitch(sample.pitch);lastCrouch=!!(sample.flags&2);
    if(doorFrozen)return read();
    const flags=(sample.flags&7)|((sample.flags&8)?0:8);
    const status=fn.advance(BigInt(sample.ns),sample.x,sample.z,flags);
    need(status===0||(status===1&&fn.read(7)===1),'AGC2 rejected input without edge proof');
    tryTransfer(feet()[0],sample.x);return read();
   },
   draw(){renderer.setCamera(camera());},
   resume(){if(fatal)throw fatal;read();paused=false;renderer.pause(false);},
   pause(){paused=true;renderer.pause(true);},
   setQuality(width){renderer.setQuality(width);},
   performance(){return {...renderer.getStats(),cluster:this.streamEvidence()};},
   evidence(){const r=renderer.getStats();return {backend:r.backend,frames:r.frames,triangles:r.triangles,
    gpuMeshBytes:r.gpuMeshBytes,gpuAtlasBytes:r.gpuAtlasBytes,sourceHashes:r.sourceHashes,visibleRawParcels:r.visibleRawParcels??[],
    recoveries:String(fn.read(6)),droppedEvents:'0',blocked:fn.read(7)===1,gpuAuditRevision:fn.read(4),...(door?{door:lastDoor,doorChanging:door.busy}:{}),
    grounded:fn.read(3)===1,yawCd:lastYaw,eyeCm:camera().eyeCm.map(String),windowWest:active.west,parcels:active.body.buildings.length,...(profile?.frameEvidence?profile.frameEvidence(fn.read):profile?.assertActive?{overlayVariant:fn.read(12),interiorNearPrisms:fn.read(13)}:{})};},
   streamEvidence(){return {windowWest:active.west,revision:active.revision,requested,prepared:latest?.west??null,
    transfers:structuredClone(transfers),source:source.stats(),effectivePrisms:fn.read(10)};},
   auditGpu:async()=>{const window=active;const a=await renderer.auditGpu();
    need(window===active,'AGC2 window changed during audit');verifyGpu(a,window.expected,window.catalog);return a;},
   dispose(){disposed=true;lifetime.abort();renderer.dispose();}
  };
 }catch(e){
  if(unsealed)try{call('rollback',initial.revision);}catch{}
  else if(pending)try{call('abort',initial.revision);}catch{}
  renderer?.dispose();throw e;
 }
}
