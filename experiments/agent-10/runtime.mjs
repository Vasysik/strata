// Composition of the real A02 renderer and A07 Rust/WASM controller.
// Both receive the same A01-decoded A05/A03 source records via prepare-s1.py.
import {createRenderer} from './render/renderer.js';
import {loadScene} from './render/scene-loader.mjs';
import {cameraFromA07} from './render/camera.mjs';
import {verifyManifest,sha} from './render/records.mjs';
import {createScenePhysics} from './physics/scene.mjs';
import {createRouteTracker} from './s1-route-tracker.mjs';
import {checkGpuAudit} from './s1-gpu-audit.mjs';
import {openNotebook} from './s1-notebook.mjs';
import {openDistrictStream} from './regression-stream.mjs';
import {openWorldNotes} from './world-notes.mjs';

const need=(ok,message)=>{if(!ok)throw Error(message);};
const sameSet=(a,b)=>a.length===b.length&&new Set(a).size===a.length&&a.every(v=>b.includes(v));
async function json(path,limit){
 const response=await fetch(new URL(path,import.meta.url),{redirect:'error'});need(response.ok&&response.body,'Missing '+path);
 const reader=response.body.getReader(),pieces=[];let total=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;total+=value.length;need(total<=limit,'Oversize '+path);pieces.push(value);}}
 finally{await reader.cancel();reader.releaseLock();}
 const bytes=new Uint8Array(total);let off=0;for(const p of pieces){bytes.set(p,off);off+=p.length;}
 return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
}
const safeInt=v=>{const n=Number(v);need(Number.isSafeInteger(n),'A07 unsafe integer');return n;};
const cd=a=>{need(Number.isFinite(a),'Invalid angle');const v=a*18000/Math.PI,f=Math.floor(v),d=v-f;return d===.5?(f%2===0?f:f+1):Math.round(v);};
const yawCd=a=>(cd(a)+18000+36000)%36000-18000;
const pitchCd=a=>Math.max(-9000,Math.min(9000,cd(a)));
export async function openS1({canvas,scene}){
 if(scene.stage==='dev-city-offline'){const {openCity}=await import('./city-runtime.mjs');return openCity({canvas,scene});}
 need(scene.stage==='s1-offline','Unknown explicit game package');
 const [{scene:renderScene,camera},physics,acoustic,expectedBatches,genesis]=await Promise.all([
  loadScene(new URL('./render/scene.json',import.meta.url)),
  json('./physics.json',32*1024*1024),json('./acoustics.json',2*1024*1024),json('./gpu-expected.json',1000000),json('./genesis.json',100000)
 ]);
 need(physics.worldId===renderScene.worldId&&physics.worldId===scene.world,'Producer WorldId mismatch');
 const read=async(path,max)=>{const r=await fetch(new URL(path,import.meta.url),{redirect:'error'});need(r.ok&&r.body,'Missing '+path);
  const reader=r.body.getReader(),parts=[];let n=0;try{for(;;){const {done,value}=await reader.read();if(done)break;n+=value.length;need(n<=max,'Oversized '+path);parts.push(value);}}finally{await reader.cancel();reader.releaseLock();}
  const b=new Uint8Array(n);let off=0;for(const p of parts){b.set(p,off);off+=p.length;}return b;};
 const [manifest,generator,parameters]=await Promise.all([read('./manifest.bin',160),read('./generator.txt',2*1024*1024),read('./params.txt',2*1024*1024)]);
 await verifyManifest(manifest,scene.world);
 need(genesis.stage==='s1-dev-candidate'&&genesis.world_id===scene.world&&genesis.generator_digest===await sha(generator)&&genesis.parameter_digest===await sha(parameters)&&new TextDecoder().decode(manifest.subarray(16,32))==='STRATA-S1-DEV001','Official external S1 genesis required');
 need(await sha(manifest)===await sha(renderScene.manifest),'A02 manifest bytes differ');
 const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join('');
 need(await sha(generator)===hex(manifest.subarray(64,96))&&await sha(parameters)===hex(manifest.subarray(96,128)),'Manifest commitments differ');
 need(physics.plan.sourceHash===scene.planHash&&physics.building===scene.building&&physics.parcel===scene.parcel&&physics.history===scene.history,'A05 identity mismatch');
 need(acoustic.schema==='strata-a06-acoustics-v1'&&acoustic.world===physics.worldId&&acoustic.building===physics.building&&acoustic.source_hash===physics.plan.sourceHash,'A06 acoustic source mismatch');
 const profile=new Map(acoustic.materials.map(m=>[m.id,m])),roomAcoustic=new Map(acoustic.rooms.map(m=>[m.id,m]));
 need(profile.size===6&&physics.plan.rooms.every(r=>roomAcoustic.has(r.id)),'Incomplete A06 acoustic metadata');
 // Initial backend explicitly WebGL2; no canvas replacement during pointer lock.
 // A02 current camera API fixes vertical FOV at 60 degrees; never fake adjustment.
 const renderer=await createRenderer(canvas,{wasmUrl:new URL('./render/strata_a02.wasm',import.meta.url),scene:renderScene,camera,backend:'webgl',landscape:true});
 try{
  // A02 reads actual uploaded vertex/texture bytes. A05 streams are independent evidence.
  const audit=async()=>{const a=await renderer.auditGpu();checkGpuAudit(a,expectedBatches,physics,renderScene.atlas);return a;};
  let gpu=await audit();
  const sim=await createScenePhysics(new URL('./physics/strata_a07_controller.wasm',import.meta.url));
  const streamed=await openDistrictStream({renderer,sim,renderScene,physics,manifest,generator,parameters,wasmBytes:await read('./terrain/strata_web.wasm',16*1024*1024),expectedBatches,baseAudit:gpu});
  const initial=streamed.first;
  need(initial.recoveries===0n&&initial.droppedEvents===0n,'A07 invalid initial scene');
  const recovery=initial.recoveries,dropped=initial.droppedEvents,tracker=createRouteTracker(physics.plan,scene.route);
  let pose=initial,last=null,paused=true,lastInput={yaw:camera.yawCd,pitch:camera.pitchCd};
  // Derive the visual eye exclusively from the A07 camera snapshot; global cm
  // are for render only, never written back to canonical controller position.
  function setEye(s){
   renderer.setCamera(cameraFromA07(physics.worldId,physics.origin,s,lastInput.yaw,lastInput.pitch));
  }
  setEye(initial);renderer.pause(true);
  function convert(s){
   need(s.recoveries===recovery&&s.droppedEvents===dropped&&s.pose,'A07 recovery/discontinuity/event overflow');
   const feet=s.pose.feet.map(safeInt),tick=safeInt(s.tick);
   if(last&&tick===last.tick){need(feet.every((v,i)=>v===last.feet[i]),'A07 changed feet without tick');return {...last,crossings:[]};}
   const observed=tracker.observe(feet,sim.events(),tick);
   const p=profile.get(s.material),room=roomAcoustic.get(observed.room);
   // A06 coefficients and room RT60 are heuristic metadata, not measured acoustics.
   // Exterior wind is a cosmetic layer; do not invent rain or industrial source.
   const audio={wind:room?.rt60_hint_ms?0.12:0.65,rain:0,hum:0,pan:0,
    stepHz:p?.step_hz??null,stepDecayMs:p?.step_decay_ms??null,rt60Ms:room?.rt60_hint_ms??0};
   last={world:physics.worldId,planHash:physics.plan.sourceHash,feet,tick,room:observed.room,crossings:observed.crossings,
         grounded:s.grounded,material:s.material,acoustic:audio};return last;
  }
  return {
   metadata(){const side={world:gpu.sourceCatalog.worldId,planHash:gpu.sourceCatalog.planHash,terrainHashes:Object.values(gpu.sourceCatalog.tileHashes)};
    return {stage:'s1-offline',world:physics.worldId,manifestVerified:true,planHash:physics.plan.sourceHash,
     building:physics.building,parcel:physics.parcel,history:physics.history,render:side,physics:{...side},
     materials:{world:acoustic.world,planHash:acoustic.source_hash,atlasHash:gpu.albedoSha256},route:scene.route};},
   explorationPlans(){return [structuredClone(physics)];},
   openNotebook(){return openWorldNotes({manifest,generator,parameters,physics,initialPosition:initial.pose.feet});},
   networkManifest(){return manifest.slice();},networkPose(){return pose?.pose?structuredClone(pose.pose):null;},
   streamEvidence(){return streamed.stats();},streamHeartbeat(){return streamed.heartbeat();},
   async auditGpu(){return streamed.audit();},
   initialView(){return {yaw:camera.yawCd*Math.PI/18000,pitch:camera.pitchCd*Math.PI/18000};},
   advance(sample){
    need(!paused,'Controller paused');streamed.check();if(streamed.blocked())return null;
    lastInput={yaw:yawCd(sample.yaw),pitch:pitchCd(sample.pitch)};
    pose=sim.advance(sample.ns,{x:sample.x,z:sample.z,climb:sample.climb,focused:!!(sample.flags&8),sprint:!!(sample.flags&1),crouch:!!(sample.flags&2),jump:!!(sample.flags&4),yaw:lastInput.yaw,pitch:lastInput.pitch});
    if(!pose.pose&&pose.tick===initial.tick&&sample.flags&8){return null;}
    streamed.update(pose.pose.feet);
    return convert(pose);
   },
   draw(){const s=renderer.getStats();need(s.ready,'A02 renderer unavailable');setEye(pose);},
   evidence(){const s=renderer.getStats();return {backend:s.backend,frames:s.frames,triangles:s.triangles,gpuMeshBytes:s.gpuMeshBytes,gpuAtlasBytes:s.gpuAtlasBytes,sourceHashes:[gpu.sourceCatalog.planHash,...Object.values(gpu.sourceCatalog.tileHashes)],gpuAuditRevision:sim.streamStatus().revision,yawCd:pose.pose?.yaw??0,eyeCm:cameraFromA07(physics.worldId,physics.origin,pose,lastInput.yaw,lastInput.pitch).eyeCm.map(String),grounded:pose.grounded,recoveries:String(pose.recoveries),droppedEvents:String(pose.droppedEvents)};},
   pause(){paused=true;sim.advance(0,{focused:false,yaw:lastInput.yaw,pitch:lastInput.pitch});streamed.setPlaying(false);},
   resume(){paused=false;streamed.setPlaying(true);},
   setQuality(width){renderer.setQuality(width);},
   dispose(){streamed.close();renderer.dispose();}
  };
 }catch(e){renderer.dispose();throw e;}
}
