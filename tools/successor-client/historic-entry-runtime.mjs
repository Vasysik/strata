import {openAgc2City} from './successor-agc2-runtime.mjs';
import {exactRead} from './successor-agc2-source.mjs';
import {historicCatalog,expectedHistoricGpu,verifyHistoricGpu} from './historic-entry-projection.mjs';
import {openHistoricInputs,hen3Packet,verifyHen3,HEN_CTX,HEN_WORLD,BASE,OUTSIDE_LEAF} from './historic-entry-source.mjs';
const STAGE='dev-city-successor-hen3';

export async function makeHistoricEntry({pageURL=location.href,fetchAsset=fetch}={}){
 const url=new URL(pageURL),variant=2;
 if(url.searchParams.has('fixedFrontDoor'))throw Error('HEN3 uses actual interactive exterior state only');
 const [input,engine]=await Promise.all([openHistoricInputs(url,fetchAsset,variant),
  exactRead(new URL('./render/strata_a02.wasm',url),16*1024*1024,'1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118',{fetchAsset})]);
 const scene=Object.freeze({stage:STAGE,contextId:HEN_CTX,sourceWorld:HEN_WORLD,firstWindowParcels:1,canonicalWorld:false,E1:false});
 const source={async window(west){if(west!==-10)throw Error('HEN3 fixed historic scene');return input;},stats:()=>({fixedHistoric:true})};
 let entered=false;
 return {scene,showMap:()=>false,async openPrism({canvas}){
  if(entered)throw Error('HEN3 already bound');entered=true;
  const profile={stage:STAGE,prefix:'a07_hen3_',startWest:-10,spawnCm:[-100000,76805,51249],initialYaw:Math.PI/2,
   candidate:()=>null,dynamicFront:OUTSIDE_LEAF,initialVariant:2,
   packet:(_,r,v)=>hen3Packet({...input,variant:v},r),assertActive:(read,_body,v)=>verifyHen3(read,v),
   frameEvidence:read=>({hostCX:read(9),hostCZ:read(11),originalRetainedPrisms:read(14),originalDeckRemoved:read(13),
    leafCount:read(15),frontDoor:read(12)===1?'open':'closed',supportMaterial:read(16)}),
   async buildInput(p,{revision,variant}){return {body:{west:-10,buildings:[{sourceHash:BASE}]},catalog:historicCatalog(p),spec:{historicEntry:{input:{...p,variant},generation:revision}}};},
   expectedGpu:expectedHistoricGpu,verifyGpu:(a,e,c)=>verifyHistoricGpu(a,e,c,e.batches.find(b=>b.doorId===OUTSIDE_LEAF)?.doorState==='open'?1:2)};
  return openAgc2City({canvas,source,physics:input.physics,engine,profile});
 }};
}
