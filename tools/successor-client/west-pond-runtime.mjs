import {openAgc2City} from './successor-agc2-runtime.mjs';
import {exactRead} from './successor-agc2-source.mjs';
import {fetchPond,pondPacket,verifyPond,POND_CONTEXT,POND_WORLD} from './west-pond-source.mjs';
import {pondCatalog,expectedPondGpu,verifyPondGpu} from './west-pond-projection.mjs';
const STAGE='dev-city-successor-wpd1';
export async function makePondEntry({pageURL=location.href,fetchAsset=fetch}={}){
 const url=new URL(pageURL);
 const [input,engine]=await Promise.all([fetchPond(url,fetchAsset),
  exactRead(new URL('./render/strata_a02.wasm',url),16*1024*1024,'1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118',{fetchAsset})]);
 const scene=Object.freeze({stage:STAGE,contextId:POND_CONTEXT,sourceWorld:POND_WORLD,firstWindowParcels:0,canonicalWorld:false,E1:false});
 const source={async window(west){if(west!==-10)throw Error('WPD1 final street and bank only');return input;},stats:()=>({fixedSourcePond:true,mixedTerrain:8,originalDry:2,standingWaterFaces:21})};
 let opened=false;
 return {scene,showMap:()=>false,async openPrism({canvas}){
  if(opened)throw Error('WPD1 player already opened');opened=true;
  const profile={stage:STAGE,prefix:'a07_pond_',startWest:-10,spawnCm:[-92463,76226,40038],initialYaw:Math.PI/2,
   candidate:()=>null,readScope:(read,w)=>w===-10&&read(9)===8&&read(10)===2,effectivePrisms:read=>read(11),
   packet:(_,r)=>pondPacket(input,r),assertActive:verifyPond,
   frameEvidence:read=>({dryTiles:read(10),mixedTiles:read(9),waterColliders:read(11),
    safeGround:read(12)===1,groundMaterial:read(13),waterLook:[14,15,16].map(read),actualWaterFaces:read(18)}),
   async buildInput(p){return {body:{west:-10,buildings:[]},catalog:pondCatalog(p),spec:{westPond:p}};},
   expectedGpu:expectedPondGpu,verifyGpu:verifyPondGpu};
  return openAgc2City({canvas,source,physics:input.physics,engine,profile});
 }};
}
