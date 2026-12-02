import {candidate,inTransferRange} from './west-handoffs-v2.mjs';
import {openAgc2City} from './successor-agc2-runtime.mjs';
import {exactRead} from './successor-agc2-source.mjs';
import {PILOT_CONTEXT,PILOT_WORLD} from './render/successor-prism-render.mjs';
import {westPaving} from './west-paving-source.mjs';
import {bindInterior} from './agc4-interior-layer.mjs';
import {westCatalog,expectedWestGPU,verifyWestGPU} from './west-projection-v2.mjs';
import {openWestUnified,unifiedPacket,verifyWestActive,AGW2_WASM} from './west-source-v2.mjs';
const STAGE='dev-city-successor-agw2',FRONT='b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675';
const UNIT='55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce';
const need=(v,m)=>{if(!v)throw Error(m)};
function doors(body,states){
 const out=[];
 if(body.historicObject){
  const d=body.historicObject.doors[0],shape=d.state_payloads[states.historic===1?'open':'closed'].raw_development_collision_solids[0];
  const p=shape.corners_xz_numerator_cm,c=k=>p.reduce((s,x)=>s+x[k],0)/(p.length*1e8);
  need(d.door_id===FRONT&&shape.xz_denominator===1e6,'Historic GUI target must match exact rendered leaf');
  out.push({tag:2,x:c(0),z:c(1),y:shape.y_range_cm.map(v=>v/100)});
 }
 if(body.heavyTarget)out.push(body.heavyTarget);
 return out;
}
export async function makeWestUnifiedEntry({pageURL=location.href,fetchAsset=fetch}={}){
 const url=new URL(pageURL);
 const fetchExact=(n,cap,h)=>exactRead(new URL(n,url),cap,h,{fetchAsset});
 const [source,physics,engine,streets]=await Promise.all([openWestUnified({url,fetchAsset}),
   fetchExact('./successor-input/agw2.wasm',16*1024*1024,AGW2_WASM),
   fetchExact('./render/strata_a02.wasm',16*1024*1024,'1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118'),westPaving(url,fetchAsset)]);
 const scene=Object.freeze({stage:STAGE,contextId:PILOT_CONTEXT,sourceWorld:PILOT_WORLD,firstWindowParcels:13,canonicalWorld:false,E1:false});
 let entered=false;
 const tokenCache=new WeakMap(),targetCache=new WeakMap();
 return {scene,showMap:()=>false,async openPrism({canvas}){
  if(entered)throw Error('AGW2 one continuous player');entered=true;
  const profile={
   stage:STAGE,prefix:'a07_unified2_',startWest:-11,spawnCm:[-100000,76805,51249],initialYaw:Math.PI/2,
   initialStates:Object.freeze({heavy:1,historic:1}),states:r=>({heavy:r(12),historic:r(14)}),
   streamState:r=>[r(12),r(14),r(15),r(19)],
   doorId:t=>t===1?UNIT:FRONT,unifiedDoors:doors,
   candidate,inTransferRange,
   packet:unifiedPacket,assertActive:(r,b,s)=>verifyWestActive(r,b.west,s),
   frameEvidence:r=>({heavyLatch:r(12),historicalLatch:r(14),doorNonce:r(15),cutActive:r(16)===1,cutPrisms:r(17),
    historicPrisms:r(18),doorTag:r(19),closedTiles:r(20),supportMaterial:r(23),heavyNear:r(13),historicEligibility:r(21),b481Prisms:r(24),h736Prisms:r(25)}),
   async buildInput(input,{revision,states}){
    let heavyToken=null,heavyTarget=null;
    if(input.heavy){
     let tokens=tokenCache.get(input.heavy);if(!tokens){tokens=new Map();tokenCache.set(input.heavy,tokens);}
     if(!tokens.has(states.heavy))tokens.set(states.heavy,await bindInterior(input.heavy,states.heavy));
     heavyToken=tokens.get(states.heavy);
     if(!targetCache.has(input.heavy)){
      const object=JSON.parse(new TextDecoder().decode(input.heavy)),p=object.portals.find(x=>x.door_id===UNIT);
      need(p&&p.xz_denominator===1e6,'AGW2 only actual 00A portal target');
      const [x,z]=p.interaction_anchor_xz_numerator_cm.map(v=>v/1e8);
      targetCache.set(input.heavy,{tag:1,x,z,y:p.y_range_cm.map(v=>v/100)});
     }
     heavyTarget=targetCache.get(input.heavy);
    }
    return {body:{...input,heavyTarget},catalog:westCatalog(input),spec:{westUnified:{input,states,generation:revision,heavyToken,streets}}};
   },
   expectedGpu:expectedWestGPU,verifyGpu:verifyWestGPU,
  };
  return openAgc2City({canvas,source,physics,engine,profile});
 }};
}
