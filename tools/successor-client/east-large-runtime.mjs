import {openAgc2City} from './successor-agc2-runtime.mjs';
import {exactRead} from './successor-agc2-source.mjs';
import {catalog,expected,verify} from './east-large-projection.mjs';
import {openEast,packet,need,CTX,WORLD,WIDE} from './east-large-source.mjs';
const stage='dev-city-successor-east-elv2';
export async function makeEastEntry({pageURL=location.href,fetchAsset=fetch}={}){
 const u=new URL(pageURL);
 const ec=u.searchParams.get('eastEntry')??'west';
 const vc=u.searchParams.get('eastVariant')??'open';
 need(u.searchParams.getAll('eastEntry').length<=1&&u.searchParams.getAll('eastVariant').length<=1&&
  ['west','east'].includes(ec)&&['open','west-closed','east-closed'].includes(vc),'ELV2 only exact independent fixed entries');
 const e=ec==='west'?0:1,v=['open','west-closed','east-closed'].indexOf(vc);
 const [input,engine]=await Promise.all([openEast(u,fetchAsset,e,v),
  exactRead(new URL('./render/strata_a02.wasm',u),16*1024*1024,'1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118',{fetchAsset})]);
 const scene=Object.freeze({stage,contextId:CTX,sourceWorld:WORLD,firstWindowParcels:1,canonicalWorld:false,E1:false});
 const source={async window(w){need(w===5,'Only exact East active tile');return input;},stats:()=>({boundedEastSource:true})};
 let opened=false;
 return {scene,showMap:()=>false,async openPrism({canvas}){
  need(!opened,'East fixed source already bound');opened=true;
  const profile={stage,prefix:'a07_east_live_',startWest:5,spawnCm:e===0?[57325,75056,32905]:[59075,75068,32905],initialYaw:Math.PI,
   candidate:()=>null,packet:(_,rev)=>packet(input,rev),
   assertActive(read){for(const [k,x] of [[8,1],[9,5],[10,1307],[11,3],[12,v],[13,e],[15,v===1?0:1],[16,v===2?0:1]])need(read(k)===x,'ELV2 matched actual native/GPU architecture');},
   frameEvidence:read=>({eastPrisms:read(10),entry:read(13),variant:read(12),supportMaterial:read(14),westOpen:read(15),eastOpen:read(16)}),
   async buildInput(p,{revision}){return {body:{west:5,buildings:[{sourceHash:WIDE}]},catalog:catalog(p),spec:{eastLarge:{input:p,generation:revision}}};},
   expectedGpu:expected,verifyGpu:(a,b,c)=>verify(a,b,c,input)};
  return openAgc2City({canvas,source,physics:input.physics,engine,profile});
 }};
}
