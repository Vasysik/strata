// Thin host for the existing asynchronous ground-page API. Only one request in flight.
import {openGroundRegions} from "../region-ground.mjs";
import {reliefPixels,vectorWater} from "./atlas-data.mjs";
let provider, busy=false;
self.onmessage=async({data})=>{
  if(busy){self.postMessage({id:data.id,error:"overlapping worker request"});return}busy=true;
  try{
    if(!provider){const res=await fetch(new URL("../nature_wasm.wasm",import.meta.url));
      if(!res.ok)throw Error("Missing pinned A03 nature_wasm.wasm (HTTP "+res.status+")");
      provider=await openGroundRegions(new Uint8Array(await res.arrayBuffer()));}
    const p=await provider.request(data.rx,data.rz),rgba=reliefPixels(p),water=vectorWater(p);
    self.postMessage({id:data.id,rx:p.rx,rz:p.rz,nature:p.natureSha256,hydro:p.waterSha256,
      context:p.context,wasm:p.wasmSha256,raw:p.sourceBytes,water,rgba},[p.sourceBytes.buffer,rgba.buffer]);
  }catch(e){self.postMessage({id:data.id,error:String(e?.message||e)})}finally{busy=false}
};
