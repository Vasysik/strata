import {openAgc2City} from './successor-agc2-runtime.mjs';
import {exactRead} from './successor-agc2-source.mjs';
import {hillsideCatalog,expectedHillsideGpu} from './hillside-projection.mjs';
import {fetchHillside,hcl1Packet,verifyHcl1,HCL_CTX,HCL_WORLD,LOWER,UPPER,CUT} from './hillside-source.mjs';
const STAGE='dev-city-successor-hcl1';
export async function makeHillsideEntry({pageURL=location.href,fetchAsset=fetch}={}){
 const url=new URL(pageURL);
 const [input,engine]=await Promise.all([fetchHillside(url,fetchAsset),
 exactRead(new URL('./render/strata_a02.wasm',url),16*1024*1024,'1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118',{fetchAsset})]);
 const scene=Object.freeze({stage:STAGE,contextId:HCL_CTX,sourceWorld:HCL_WORLD,firstWindowParcels:2,canonicalWorld:false,E1:false});
 const source={async window(west){if(west!==-9)throw Error('HCL1 fixed active cut scope');return input;},stats:()=>({fixedHillside:true})};
 let entered=false;
 return {scene,showMap:()=>false,async openPrism({canvas}){
  if(entered)throw Error('HCL1 session already bound');entered=true;
  const profile={stage:STAGE,prefix:'a07_hillside_live_',startWest:-9,spawnCm:[-87500,76840,51250],initialYaw:-Math.PI/2,
   candidate:()=>null,packet:(_,r)=>hcl1Packet(input,r),assertActive:verifyHcl1,
   frameEvidence:read=>({hostCX:read(9),hostCZ:read(11),cutActive:read(12)===1,
    retainedTriangles:read(13),cutWalls:read(14),bedFaces:read(15),originalTargetColumns:read(16),supportMaterial:read(17)}),
   async buildInput(p){return {body:{west:-9,buildings:[{sourceHash:LOWER},{sourceHash:UPPER}]},catalog:hillsideCatalog(p),spec:{hillside:p}};},
   expectedGpu:expectedHillsideGpu,
   verifyGpu(a,e,c){
    const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
    if(a.backend!=='WebGL2'||!Object.keys(e).every(k=>same(a[k],e[k]))||!same(a.sourceCatalog,c)||!same(a.nearSourceCatalog,c)||
      a.batches.filter(b=>b.kind==='hillside-cut'&&b.sourceHash===CUT&&b.count===816).length!==1)
      throw Error('Actual A02 hillside GPU output does not match the verified replacement');
   }
  };
  return openAgc2City({canvas,source,physics:input.physics,engine,profile});
 }};
}
