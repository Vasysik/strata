import {openAgc2City} from './successor-agc2-runtime.mjs';
import {exactRead} from './successor-agc2-source.mjs';
import {historicCatalog,expectedHistoricGpu,verifyHistoricGpu} from './historic-entry-projection.mjs';
import {openHistoricInputs,hen2Packet,verifyHen2,HEN_CTX,HEN_WORLD,BASE} from './historic-entry-source.mjs';
const STAGE='dev-city-successor-hen2';

export async function makeHistoricEntry({pageURL=location.href,fetchAsset=fetch}={}){
 const url=new URL(pageURL),fixed=url.searchParams.get('fixedFrontDoor');
 if(fixed!==null&&(fixed!=='closed'||url.searchParams.get('qa')!=='1'))throw Error('HEN2 fixed closed comparison is QA only');
 const variant=fixed===null?1:2;
 const [input,engine]=await Promise.all([openHistoricInputs(url,fetchAsset,variant),
  exactRead(new URL('./render/strata_a02.wasm',url),16*1024*1024,'1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118',{fetchAsset})]);
 const scene=Object.freeze({stage:STAGE,contextId:HEN_CTX,sourceWorld:HEN_WORLD,firstWindowParcels:1,canonicalWorld:false,E1:false});
 const source={async window(west){if(west!==-10)throw Error('HEN2 fixed historic scene');return input;},stats:()=>({fixedHistoric:true})};
 let entered=false;
 return {scene,showMap:()=>false,async openPrism({canvas}){
  if(entered)throw Error('HEN2 already bound');entered=true;
  const profile={stage:STAGE,prefix:'a07_hen2_',startWest:-10,spawnCm:[-100000,76805,51249],initialYaw:Math.PI/2,
   candidate:()=>null,packet:(_,r)=>hen2Packet(input,r),assertActive:read=>verifyHen2(read,variant),
   frameEvidence:read=>({hostCX:read(9),hostCZ:read(11),originalRetainedPrisms:read(14),originalDeckRemoved:read(13),
    leafCount:read(15),fixedFrontDoor:read(12)===1?'open':'closed',supportMaterial:read(16)}),
   async buildInput(p,{revision}){return {body:{west:-10,buildings:[{sourceHash:BASE}]},catalog:historicCatalog(p),spec:{historicEntry:{input:p,generation:revision}}};},
   expectedGpu:expectedHistoricGpu,verifyGpu:(a,e,c)=>verifyHistoricGpu(a,e,c,variant)};
  return openAgc2City({canvas,source,physics:input.physics,engine,profile});
 }};
}
