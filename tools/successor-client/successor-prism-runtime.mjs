// Shared A10 player/runtime entry for the bounded local successor prism pilot.
import {projectScene,sha} from './render/records.mjs';
import {cameraFromA07} from './render/camera.mjs';
import {decodePilotScene,pilotCatalog,expectedPilotGpu,verifyPilotGpuAudit,
 PILOT_CONTEXT,PILOT_WORLD,PILOT_TERRAIN_BODY} from './render/successor-prism-render.mjs';

export const PRISM_STAGE='dev-city-successor-prism';
const SPAWN=Object.freeze([-101250,76800,48750]);
const PHYSICS_SHA='25097bc10ce35f61a7e9f5ee6c9e39a33de58023bb09c6d0837982df9696814f';
const ENGINE_SHA='1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118';
const local=new Set(['127.0.0.1','localhost']);
const seq=['reserve','prepare','validate','commit','abort','rollback','seal','advance','read'];
const need=(v,m)=>{if(!v)throw Error(m);};
export class PilotBlocked extends Error{
 constructor(code,message){super(message);this.code=code;}
}
const typed=(v,c,m)=>{if(!v)throw new PilotBlocked(c,m);};

async function loadExact(path,expected,max,fetchAsset=fetch){
 const r=await fetchAsset(new URL(path,import.meta.url),{redirect:'error',cache:'no-store'});
 typed(r.ok&&r.body,'SUCCESSOR_PILOT_ASSET_MISSING','Отсутствует обязательный файл локального мира: '+path);
 const reader=r.body.getReader(),pieces=[];let n=0;
 try{for(;;){const x=await reader.read();if(x.done)break;n+=x.value.length;
  typed(n<=max,'SUCCESSOR_PILOT_ASSET_INVALID','Обязательный файл превышает лимит: '+path);pieces.push(x.value);}}
 finally{try{await reader.cancel();}finally{reader.releaseLock();}}
 const b=new Uint8Array(n);let off=0;for(const p of pieces){b.set(p,off);off+=p.length;}
 typed(await sha(b)===expected,'SUCCESSOR_PILOT_ASSET_INVALID','Исходный хеш обязательного файла не совпадает: '+path);
 return b;
}

export async function makePrismEntry({raw,pins,pageURL=location.href,fetchAsset=fetch}){
 const url=new URL(pageURL);
 typed(url.protocol==='http:'&&local.has(url.hostname),'SUCCESSOR_DEV_ONLY','Новый мир доступен только на локальном DEV-сервере.');
 typed(pins?.schema==='strata-a10-prism-pilot-v1'&&pins.terrainSha256===PILOT_TERRAIN_BODY&&pins.physicsSha256===PHYSICS_SHA,
  'SUCCESSOR_PILOT_ASSET_INVALID','Нет закреплённого WASM-модуля физики и несущего рельефа.');
 const [terrainBody,physicsWasm]=await Promise.all([
  loadExact('./successor-input/dev-terrain.json',pins.terrainSha256,100000,fetchAsset),
  loadExact('./successor-input/a07-successor-prism.wasm',pins.physicsSha256,16*1024*1024,fetchAsset)]);
 const parcels=[];
 for(const parcel of raw.parcels){const loaded=await raw.load(parcel);
  typed(loaded.nonAxisAligned&&loaded.rawBytes instanceof Uint8Array,
   'SUCCESSOR_PILOT_ASSET_INVALID','Точный поворотный пакет здания отсутствует.');
  parcels.push({parcel,rawBytes:loaded.rawBytes});}
 const input={terrainBody,parcels};
 const decoded=await decodePilotScene(input);
 const scene=Object.freeze({stage:PRISM_STAGE,contextId:PILOT_CONTEXT,sourceWorld:PILOT_WORLD,
  canonicalWorld:false,E1:false,closedDevelopmentPresence:false});
 let opened=false;
 return Object.freeze({scene,showMap:()=>false,async openPrism({canvas}){
  typed(!opened,'SUCCESSOR_PILOT_ASSET_INVALID','Этот сеанс уже открыт.');opened=true;
  return openPrismCity({canvas,input,decoded,physicsWasm,fetchAsset});
 }});
}

export function buildAGS1(decoded,revision,spawn=SPAWN){
 need(Number.isSafeInteger(revision)&&revision>=1&&revision<=0xffffffff&&Array.isArray(spawn)&&
  spawn.length===3&&spawn.every(Number.isSafeInteger),'Invalid pilot revision or spawn');
 const parts=[decoded.manifest,...decoded.entries.map(e=>e.bytes),...decoded.bodies];
 need(parts.length===11&&parts[0]?.length===160&&parts.slice(1,9).every(b=>b.length===1057)&&
  parts.slice(9).every(b=>b instanceof Uint8Array&&b.length>0&&b.length<=256*1024),'AGS1 input inventory');
 const size=4+32+4+24+4+4+parts.reduce((n,p)=>n+4+p.length,0);
 const b=new Uint8Array(size),v=new DataView(b.buffer);let off=0;
 const put=p=>{b.set(p,off);off+=p.length;};
 const u32=n=>{v.setUint32(off,n,true);off+=4;};
 const i64=n=>{v.setBigInt64(off,BigInt(n),true);off+=8;};
 const body=p=>{u32(p.length);put(p);};
 put(new TextEncoder().encode('AGS1'));
 put(Uint8Array.from(PILOT_CONTEXT.match(/../g),h=>parseInt(h,16)));
 u32(revision);spawn.forEach(i64);body(parts[0]);
 u32(8);for(const p of parts.slice(1,9))body(p);
 u32(2);for(const p of parts.slice(9))body(p);
 need(off===size,'AGS1 length mismatch');
 return b;
}

async function openPrismCity({canvas,input,decoded,physicsWasm,fetchAsset}){
 const {createRenderer}=await import('./render/renderer.js');
 const {instance}=await WebAssembly.instantiate(physicsWasm,{});
 const w=instance.exports,fn={};
 for(const n of seq){
  const f=w['a07_successor_'+n];
  typed(typeof f==='function','SUCCESSOR_PILOT_ABI_INVALID','Физика нового мира не экспортирует '+n);
  fn[n]=f;
 }
 typed(w.memory instanceof WebAssembly.Memory,'SUCCESSOR_PILOT_ABI_INVALID','Нет памяти WASM физики нового мира.');
 const revision=1,packet=buildAGS1(decoded,revision),catalog=pilotCatalog(decoded),renderSpec={successorPrism:input};
 let renderer=null,pending=false,unsealed=false,paused=true,lastCrouch=false,lastYaw=0,lastPitch=0;
 const call=(name,...args)=>{const status=fn[name](...args);need(status===0,'A07 '+name+' rejected ('+status+')');};
 const feet=()=>[0,1,2].map(n=>fn.read(n));
 const camera=()=>{const p=feet(),eye=[p[0],p[1]+(lastCrouch?1.12:1.63),p[2]];
  return cameraFromA07(PILOT_CONTEXT,[0,0,0],{eye},lastYaw,lastPitch);};
 const yaw=a=>(Math.round(a*18000/Math.PI)+18000+36000)%36000-18000;
 const pitch=a=>Math.max(-9000,Math.min(9000,Math.round(a*18000/Math.PI)));
 function read(){
  const p=feet().map(v=>Math.round(v*100)),tick=fn.read(5),recoveries=fn.read(6);
  need(p.every(Number.isSafeInteger)&&Number.isSafeInteger(tick)&&recoveries===0&&fn.read(4)===revision,
   'Unverified successor physical state');
  return {world:PILOT_CONTEXT,contextId:PILOT_CONTEXT,feet:p,tick,room:null,planHash:null,crossings:[],
   grounded:fn.read(3)===1,material:0,acoustic:{wind:.62,rain:0,hum:0,pan:0,stepHz:null,stepDecayMs:null,rt60Ms:0}};
 }
 try{
  const ptr=fn.reserve(packet.length);
  typed(Number.isSafeInteger(ptr)&&ptr>0&&ptr+packet.length<=w.memory.buffer.byteLength,
   'SUCCESSOR_PILOT_ABI_INVALID','Не удалось закрепить точные байты сцены AGS1.');
  new Uint8Array(w.memory.buffer,ptr,packet.length).set(packet);
  call('prepare');pending=true;call('validate',revision);
  // Double-check the original A02 binary and derive expected bytes independently of GPU upload/readback.
  const engine=await loadExact('./render/strata_a02.wasm',ENGINE_SHA,16*1024*1024,fetchAsset);
  const a02=(await WebAssembly.instantiate(engine,{})).instance.exports;
  const expected=await expectedPilotGpu(await projectScene(a02,renderSpec));
  const engineURL=URL.createObjectURL(new Blob([engine],{type:'application/wasm'}));
  try{
   renderer=await createRenderer(canvas,{wasmUrl:engineURL,scene:renderSpec,startPaused:true,backend:'webgl',landscape:true,
    camera:{worldId:PILOT_CONTEXT,eyeCm:[BigInt(SPAWN[0]),BigInt(SPAWN[1]+163),BigInt(SPAWN[2])],yawCd:0,pitchCd:0}});
  }finally{URL.revokeObjectURL(engineURL);}
  const audit=await renderer.auditGpu();
  verifyPilotGpuAudit(audit,expected,catalog);
  call('commit',revision);pending=false;unsealed=true;
  call('seal',revision);unsealed=false;
  read();renderer.setCamera(camera());
  return {
   metadata(){return {stage:PRISM_STAGE,contextId:PILOT_CONTEXT,sourceWorld:PILOT_WORLD,world:PILOT_CONTEXT,
    canonicalWorld:false,manifestVerified:true,planCount:0,rawBuildingCount:2,signedNotesAccepted:false};},
   initialView(){return {yaw:0,pitch:0};},
   createSuccessorExploration(){return {observe(){},history:()=>null,discovered:()=>[],
    canNote:()=>false,canDiscover:()=>false};},
   advance(sample){
    need(!paused,'Pilot controls paused');
    lastYaw=yaw(sample.yaw);lastPitch=pitch(sample.pitch);lastCrouch=!!(sample.flags&2);
    const flags=(sample.flags&7)|((sample.flags&8)?0:8);
    const status=fn.advance(BigInt(sample.ns),sample.x,sample.z,flags);
    need(status===0||(status===1&&fn.read(7)===1),'A07 input rejected without bounded-edge proof');
    return read();
   },
   draw(){renderer.setCamera(camera());},
   resume(){read();paused=false;renderer.pause(false);},
   pause(){paused=true;renderer.pause(true);},
   setQuality(width){renderer.setQuality(width);},
   performance(){return renderer.getStats();},
   evidence(){const r=renderer.getStats();return {backend:r.backend,frames:r.frames,triangles:r.triangles,
    gpuMeshBytes:r.gpuMeshBytes,gpuAtlasBytes:r.gpuAtlasBytes,sourceHashes:r.sourceHashes,visibleRawParcels:r.visibleRawParcels??[],
    recoveries:String(fn.read(6)),droppedEvents:'0',blocked:fn.read(7)===1,gpuAuditRevision:fn.read(4),
    grounded:fn.read(3)===1,yawCd:lastYaw,eyeCm:camera().eyeCm.map(String)};},
   auditGpu:async()=>{const a=await renderer.auditGpu();verifyPilotGpuAudit(a,expected,catalog);return a;},
   dispose(){renderer.dispose();}
  };
 }catch(e){
  if(unsealed)try{call('rollback',revision);}catch{}
  else if(pending)try{call('abort',revision);}catch{}
  renderer?.dispose();throw e;
 }
}
