// Composition of the real A02 renderer and A07 Rust/WASM controller.
// Both receive the same A01-decoded A05/A03 source records via prepare-s1.py.
import {createRenderer} from './render/renderer.js';
import {loadScene} from './render/scene-loader.mjs';
import {createScenePhysics} from './physics/scene.mjs';
import {createRouteTracker} from './s1-route-tracker.mjs';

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
 const [{scene:renderScene,camera},physics,acoustic]=await Promise.all([
  loadScene(new URL('./render/scene.json',import.meta.url)),
  json('./physics.json',32*1024*1024),json('./acoustics.json',2*1024*1024)
 ]);
 need(physics.worldId===renderScene.worldId&&physics.worldId===scene.world,'Producer WorldId mismatch');
 need(physics.plan.sourceHash===scene.planHash&&physics.building===scene.building&&physics.parcel===scene.parcel&&physics.history===scene.history,'A05 identity mismatch');
 need(acoustic.schema==='strata-a06-acoustics-v1'&&acoustic.world===physics.worldId&&acoustic.building===physics.building&&acoustic.source_hash===physics.plan.sourceHash,'A06 acoustic source mismatch');
 const profile=new Map(acoustic.materials.map(m=>[m.id,m])),roomAcoustic=new Map(acoustic.rooms.map(m=>[m.id,m]));
 need(profile.size===6&&physics.plan.rooms.every(r=>roomAcoustic.has(r.id)),'Incomplete A06 acoustic metadata');
 // Initial backend explicitly WebGL2; no canvas replacement during pointer lock.
 // A02 current camera API fixes vertical FOV at 60 degrees; never fake adjustment.
 const renderer=await createRenderer(canvas,{wasmUrl:new URL('./render/strata_a02.wasm',import.meta.url),scene:renderScene,camera,backend:'webgl'});
 try{
  // Wait for A02 to report actual projected/uploaded source hashes after drawing.
  const expected=[physics.plan.sourceHash,...physics.tiles.map(t=>t.sourceHash)];
  let stats;
  for(let i=0;i<180;i++){
   await new Promise(resolve=>requestAnimationFrame(resolve));stats=renderer.getStats();
   if(stats.ready&&stats.frames>0&&Array.isArray(stats.sourceHashes))break;
  }
  need(stats?.ready&&stats.worldId===physics.worldId&&stats.frames>0&&sameSet(stats.sourceHashes,expected)&&stats.gpuAtlasBytes===416160,'A02 actual source/atlas mismatch');
  const actualTiles=physics.tiles.filter(t=>stats.sourceHashes.includes(t.sourceHash));
  const tileHashes=Object.fromEntries(actualTiles.map(t=>[t.chunk.join(','),t.sourceHash]));
  need(Object.keys(tileHashes).length===physics.tiles.length,'Missing rendered terrain');
  const sim=await createScenePhysics(new URL('./physics/strata_a07_controller.wasm',import.meta.url));
  const initial=sim.load(physics,{worldId:stats.worldId,planHash:physics.plan.sourceHash,tileHashes});
  const recovery=initial.recoveries,dropped=initial.droppedEvents,tracker=createRouteTracker(physics.plan,scene.route);
  let pose=initial,last=null,paused=true,lastInput={yaw:camera.yawCd,pitch:camera.pitchCd};
  // Derive the visual eye exclusively from the A07 camera snapshot; global cm
  // are for render only, never written back to canonical controller position.
  function setEye(s){
   const eyeCm=s.eye.map((v,i)=>{need(Number.isFinite(v),'Nonfinite A07 eye');return safeInt(BigInt(physics.origin[i])+BigInt(Math.round(v*100)));});
   renderer.setCamera({worldId:physics.worldId,eyeCm,yawCd:s.pose?.yaw??lastInput.yaw,pitchCd:s.pose?.pitch??lastInput.pitch});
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
   metadata(){const side={world:stats.worldId,planHash:physics.plan.sourceHash,terrainHashes:actualTiles.map(t=>t.sourceHash)};
    return {stage:'s1-offline',world:physics.worldId,manifestVerified:true,planHash:physics.plan.sourceHash,
     building:physics.building,parcel:physics.parcel,history:physics.history,render:side,physics:{...side},
     materials:{world:acoustic.world,planHash:acoustic.source_hash,atlasHash:renderScene.atlas.albedoSha256},route:scene.route};},
   initialView(){return {yaw:camera.yawCd*Math.PI/18000,pitch:camera.pitchCd*Math.PI/18000};},
   advance(sample){
    need(!paused,'Controller paused');
    lastInput={yaw:yawCd(sample.yaw),pitch:pitchCd(sample.pitch)};
    pose=sim.advance(sample.ns,{x:sample.x,z:sample.z,climb:sample.climb,focused:!!(sample.flags&8),sprint:!!(sample.flags&1),crouch:!!(sample.flags&2),jump:!!(sample.flags&4),yaw:lastInput.yaw,pitch:lastInput.pitch});
    if(!pose.pose&&pose.tick===initial.tick){pose=sim.advance(16666667,{focused:true,yaw:lastInput.yaw,pitch:lastInput.pitch});}
    return convert(pose);
   },
   draw(){const s=renderer.getStats();need(s.ready,'A02 renderer unavailable');setEye(pose);},
   pause(){paused=true;sim.advance(0,{focused:false,yaw:lastInput.yaw,pitch:lastInput.pitch});renderer.pause(true);},
   resume(){paused=false;renderer.pause(false);},
   setQuality(width){renderer.setQuality(width);},
   dispose(){renderer.dispose();}
  };
 }catch(e){renderer.dispose();throw e;}
}
