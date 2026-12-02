import {openAgc2City} from './successor-agc2-runtime.mjs';
import {PILOT_CONTEXT,PILOT_WORLD,PILOT_TERRAIN_BODY} from './render/successor-prism-render.mjs';
import {ensembleCatalog,expectedEnsembleGpu,verifyEnsembleGpuAudit} from './render/successor-ensemble-render.mjs';
import {STREET_SHA} from './render/successor-ensemble-street.mjs';
import {LANDING_SHA,LANDING_WASM,createLandingExploration,loadLandingTrace} from './successor-landing-trace.mjs';
import {exactRead} from './successor-agc2-source.mjs';
import {openEnsembleSource,verifyEnsembleWindow,ensemblePacket,ENSEMBLE_INDEX,ENSEMBLE_RECEIPT} from './successor-ensemble-source.mjs';

export const ENSEMBLE_STAGE='dev-city-successor-agc3';
const ENGINE_SHA='1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118';
const ENTRY=Object.freeze({
 core:{code:0,west:-11,spawnCm:[-101250,76800,48750],yaw:0},
 tower:{code:1,west:-10,spawnCm:[-96250,76534,45340],yaw:Math.PI},
 civic:{code:2,west:-9,spawnCm:[-88509,76434,43991],yaw:3*Math.PI/4}
});
const need=(v,m)=>{if(!v)throw Error(m);};
export async function makeEnsembleEntry({pins,pageURL=location.href,fetchAsset=fetch}){
 const url=new URL(pageURL),approach=url.searchParams.get('approach')??'core';
 need(url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname),'AGC3 local DEV only');
 need(Object.hasOwn(ENTRY,approach),'AGC3 unknown immutable starting approach');
 const entry=ENTRY[approach];
 need(pins?.schema==='strata-a10-agc3-ensemble-local-v1'&&pins.terrainSha256===PILOT_TERRAIN_BODY&&
  pins.indexSha256===ENSEMBLE_INDEX&&pins.receiptSha256===ENSEMBLE_RECEIPT&&/^[a-f0-9]{64}$/.test(pins.physicsSha256),
  'AGC3 cannot start without exact City source and independent A07 release digest');
 need(pins.streetSha256===STREET_SHA,"Missing separate road-render-only content pin");
 const [source,physics,engine,streetBytes]=await Promise.all([
  openEnsembleSource({pins,baseURL:pageURL,fetchAsset}),
  exactRead(new URL('./successor-input/agc3.wasm',url),16*1024*1024,pins.physicsSha256,{fetchAsset}),
  exactRead(new URL('./render/strata_a02.wasm',url),16*1024*1024,ENGINE_SHA,{fetchAsset}),
  exactRead(new URL('./successor-input/street-rational.json',url),32000,STREET_SHA,{fetchAsset})]);
 let trace=null;
 if(pins.landingTraceSha256!==undefined){
  need(pins.landingTraceSha256===LANDING_SHA&&pins.physicsSha256===LANDING_WASM,'No independent supported-landing trace pairing');
  trace=await loadLandingTrace(pageURL,fetchAsset);
 }
 const start=Object.freeze({stage:ENSEMBLE_STAGE,contextId:PILOT_CONTEXT,sourceWorld:PILOT_WORLD,
  firstWindowParcels:pins.windows[String(entry.west)].count,canonicalWorld:false,E1:false,closedDevelopmentPresence:false});
 let opened=false;
 return Object.freeze({scene:start,showMap:()=>false,async openPrism({canvas}){
  need(!opened,'AGC3 accepted immutable starting approach already bound to this player');opened=true;
  const profile={
   // Query adjacent windows only while moving toward them. A switch must not prime its own
   // reverse lane just because the newly accepted pose is still inside the physical overlap.
   candidate(west,x,dx){
    if(west===-11&&x>-1007&&dx>.005)return -10;
    if(west===-10&&x<-990&&dx<-.005)return -11;
    if(west===-10&&x>-906&&dx>.005)return -9;
    if(west===-9&&x<-889&&dx<-.005)return -10;
    return null;
   },
   inTransferRange(from,to,x){
    if(from===-11&&to===-10)return x>=-997&&x<=-970;
    if(from===-10&&to===-11)return x<=-998.25&&x>=-1000;
    if(from===-10&&to===-9)return x>=-897&&x<=-880;
    if(from===-9&&to===-10)return x<=-898.25&&x>=-900;
    return false;
   },
   ...(trace?{createExploration:observe=>createLandingExploration(trace,observe),physicsAuthoritySha256:pins.physicsSha256}:{}),
   stage:ENSEMBLE_STAGE,prefix:'a07_ensemble_',startWest:entry.west,spawnCm:entry.spawnCm,initialYaw:entry.yaw,
   async buildInput(input){
    const body=await verifyEnsembleWindow(input,pins);
    return {body,catalog:ensembleCatalog(body),spec:{successorEnsemble:{input,pins,streetBytes}}};
   },
   packet:(body,rev)=>ensemblePacket(body,rev,pins,entry.code),expectedGpu:expectedEnsembleGpu,verifyGpu:verifyEnsembleGpuAudit
  };
  return openAgc2City({canvas,source,physics,engine,profile});
 }});
}
