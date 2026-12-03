import {makeRegionCache} from './region-cache.mjs';
import {openNatureRegions} from './nature-regions.mjs';
let cache,ready;
const init=async()=>{const r=await fetch(new URL('./nature_wasm.wasm',import.meta.url),{redirect:'error'});if(!r.ok)throw Error('nature WASM unavailable');const bytes=new Uint8Array(await r.arrayBuffer());if(bytes.length!==92886)throw Error('nature WASM size');cache=await makeRegionCache(openNatureRegions,bytes);};
self.onmessage=async({data:m})=>{
 try{
  if(m?.type!=='region'||!Number.isSafeInteger(m.id)||m.id<1)throw Error('invalid worker request');
  await (ready??=init());
  const r=cache.get(m.rx,m.rz,m.level);
  self.postMessage({id:m.id,region:r,stats:cache.stats()},[r.bytes.buffer,...(r.water?[r.water.buffer]:[])]);
 }catch(e){self.postMessage({id:m?.id,error:String(e)});}
};
