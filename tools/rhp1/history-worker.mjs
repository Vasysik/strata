// Load once per Worker. The draw/input thread never instantiates the planner.
import {openRegionalHistory} from './regional-history.mjs';
async function bytes(url){const r=await fetch(url);if(!r.ok)throw Error('missing producer: '+url);return new Uint8Array(await r.arrayBuffer());}
const urls=['./rhp1.wasm','./nature_wasm.wasm'].map(s=>new URL(s,import.meta.url));
let api,queue=Promise.resolve();
self.onmessage=({data:{id,rx,rz,natureSha256}})=>{queue=queue.then(async()=>{
  try{api??=await openRegionalHistory(...await Promise.all(urls.map(bytes)));const page=await api.request(rx,rz,{expectedNatureSha256:natureSha256});self.postMessage({id,page});}
  catch(e){self.postMessage({id,error:String(e)});}
});};
