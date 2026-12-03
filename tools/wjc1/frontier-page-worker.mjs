import {openGroundRegions, verifyGroundSeam} from './region-ground.mjs';
// Worker starts only after the actual player walks toward the western edge. No exported region bytes.
const H=['8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7','08c8f8573d3cee36028b6fa09117b5237dc079fc35665c690adde27f4cd772a4','184350c58919f86c0de93b6af43eade7e1dbea2418c0dd4b5a181e7fed82d241'];
self.onmessage=async({data})=>{try{
 if(data!=='west-source')throw Error('Unsupported western source');
 const wasm=await fetch(new URL('./nature.wasm',import.meta.url));if(!wasm.ok)throw Error('A03 missing');
 const g=await openGroundRegions(new Uint8Array(await wasm.arrayBuffer()));
 const [page,south]=await Promise.all([g.request(-1,0),g.request(-1,-1)]);verifyGroundSeam(south,page);
 if([page.natureSha256,page.waterSha256,south.waterSha256].some((x,i)=>x!==H[i]))throw Error('WTC1 A03 source mismatch');
 const bytes=[page.sourceBytes,page.waterBytes,south.waterBytes].map(x=>x.slice());
 postMessage({bytes},bytes.map(a=>a.buffer));
}catch(e){postMessage({error:String(e)})}};
