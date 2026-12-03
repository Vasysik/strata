// One game runtime, actual DEV city package. A02 and A07 are the only engine/controller.
import {createRenderer} from './render/renderer.js';
import {cameraFromA07} from './render/camera.mjs';
import {openDevelopmentPhysics} from './physics/development-physics.mjs';
import {createDistrictStream} from './district-stream.mjs';
import {openCitySource,readAsset} from './city-source.mjs';
import {openWorldNotes} from './world-notes.mjs';
const need=(v,m)=>{if(!v)throw Error(m);};
const safe=v=>{const n=Number(v);need(Number.isSafeInteger(n),'Physical integer range');return n;};
const yawCd=a=>(Math.round(a*18000/Math.PI)+18000+36000)%36000-18000;
const pitchCd=a=>Math.max(-9000,Math.min(9000,Math.round(a*18000/Math.PI)));
export async function openCity({canvas,scene}){
 const source=await openCitySource(scene);
 let renderer,stream,horizon;
 try{
  const initial=await source.build(source.catalog.spawn,1);
  const [admissionWasm,physicsWasm]=await Promise.all([readAsset('./physics/strata_a07_dev_admission.wasm',16*1024*1024,scene.physics.admissionSha256),readAsset('./physics/strata_a07_controller.wasm',16*1024*1024,scene.physics.controllerSha256)]);
  const sim=await openDevelopmentPhysics({admissionWasm,physicsWasm,canonicalWorld:false,contextId:scene.contextId,sourceWorld:scene.sourceWorld,context:source.context});
  const camera={worldId:scene.contextId,eyeCm:source.catalog.spawn.map((v,i)=>BigInt(v+(i===1?163:0))),yawCd:0,pitchCd:0};
  renderer=await createRenderer(canvas,{wasmUrl:new URL('./render/strata_a02.wasm',import.meta.url),scene:initial.render,camera,backend:'webgl',landscape:true,cityHorizon:scene.horizon===true});
  stream=await createDistrictStream({renderer,sim,source,initial});
  let pose=stream.first,paused=true,lastInput={yaw:pose.pose.yaw,pitch:pose.pose.pitch};
  function draw(){renderer.setCamera(cameraFromA07(scene.contextId,source.origin,pose,lastInput.yaw,lastInput.pitch));}
  draw();
  if(scene.horizon){const {createHorizonStream}=await import('./render/horizon.mjs');horizon=createHorizonStream(renderer,source.horizonProvider);horizon.update(pose.pose.feet);}
  const snapshots=()=>{const p=pose.pose,feet=p.feet.map(safe),found=pose.grounded?source.roomAt(feet,stream.active().parcels):null;
   const events=sim.events();need(!events.some(e=>e.kind===4)&&pose.recoveries===0n&&pose.droppedEvents===0n,'A07 recovery/discontinuity');
   return {world:scene.contextId,contextId:scene.contextId,planHash:found?.planHash??null,feet,tick:safe(pose.tick),room:found?.room??null,crossings:[],portalEvents:events.map(e=>({...e,tick:String(e.tick)})),grounded:pose.grounded,material:pose.material,acoustic:source.acoustic?.sample(found,pose.material,feet,pose.grounded,stream.active().parcels)??{wind:found?0.12:0.65,rain:0,hum:0,pan:0,stepHz:null,stepDecayMs:null,rt60Ms:0}};
  };
  return {
   metadata(){return {stage:'dev-city-offline',canonicalWorld:false,contextId:scene.contextId,sourceWorld:scene.sourceWorld,world:scene.contextId,citySha256:source.catalog.citySha256,grammarSha256:source.catalog.grammarSha256,planCount:Object.keys(source.catalog.plans).length,manifestVerified:true};},
   performance(){const s=renderer.getStats();return {frames:s.frames,frameMs:s.frameMs,cpuSubmitMs:s.cpuSubmitMs,frameSamples:s.frameSamples,drawCalls:s.drawCalls,triangles:s.triangles,gpuMeshBytes:s.gpuMeshBytes,gpuAtlasBytes:s.gpuAtlasBytes,stream:stream.heartbeat(),horizon:horizon?.stats()??null};},
   networkManifest(){return source.devManifest.slice();},networkPose(){const p=pose.pose;return p?{...p,feet:p.feet.slice(),velocity:p.velocity.slice()}:null;},
   explorationPlans(){return Object.values(source.catalog.plans);},
   openNotebook(){return openWorldNotes({manifest:source.devManifest,generator:source.context,parameters:source.parameters,physics:{worldId:scene.contextId},initialPosition:pose.pose.feet,roomValidator:feet=>!!source.roomAt(feet)});},
   initialView(){return {yaw:lastInput.yaw*Math.PI/18000,pitch:lastInput.pitch*Math.PI/18000};},
   advance(sample){
    need(!paused,'Controller paused');stream.check();if(stream.blocked())return null;
    lastInput={yaw:yawCd(sample.yaw),pitch:pitchCd(sample.pitch)};
    pose=sim.advance(sample.ns,{x:sample.x,z:sample.z,climb:sample.climb,focused:!!(sample.flags&8),sprint:!!(sample.flags&1),crouch:!!(sample.flags&2),jump:!!(sample.flags&4),yaw:lastInput.yaw,pitch:lastInput.pitch});
    need(pose.pose,'Missing A07 physical pose');stream.update(pose.pose.feet);horizon?.update(pose.pose.feet);return snapshots();
   },
   draw,async auditGpu(){return stream.audit();},streamEvidence(){return {...stream.stats(),horizon:horizon?.stats()??null};},async auditHorizon(){return horizon?await horizon.audit():null;},streamHeartbeat(){return stream.heartbeat();},
   evidence(){const s=renderer.getStats();return {backend:s.backend,frames:s.frames,triangles:s.triangles,gpuMeshBytes:s.gpuMeshBytes,gpuAtlasBytes:s.gpuAtlasBytes,sourceHashes:s.sourceHashes,gpuAuditRevision:sim.streamStatus().revision,yawCd:pose.pose.yaw,eyeCm:cameraFromA07(scene.contextId,source.origin,pose,lastInput.yaw,lastInput.pitch).eyeCm.map(String),grounded:pose.grounded,recoveries:String(pose.recoveries),droppedEvents:String(pose.droppedEvents)};},
   pause(){horizon?.setPlaying(false);paused=true;if(!stream.blocked())sim.advance(0,{focused:false,yaw:lastInput.yaw,pitch:lastInput.pitch});stream.setPlaying(false);},
   resume(){stream.check();horizon?.setPlaying(true);paused=false;stream.setPlaying(true);},setQuality(w){renderer.setQuality(w);},dispose(){horizon?.close();stream.close();renderer.dispose();}
  };
 }catch(e){horizon?.close();if(stream)stream.close();else source.close();renderer?.dispose();throw e;}
}
