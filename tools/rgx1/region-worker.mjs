import {openGroundRegions,verifyGroundSeam} from './region-ground.mjs';
import {compileTrustedPair} from './admission.mjs';
const hash=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('');
const need=(v,m)=>{if(!v)throw Error(m)};
const A=['a7c55ded38d30af9e04313e8370ceb1a925923e24b56cef467078825116d390f','ac3119851f713d9d69da7c003a064007756c478a7308baa86c9f50c3587f74fe'];
const B=['9e6067182e268a541c36ce9498a7dde06709bc26e67d90b7413608781f1c8729','7309ecee42a11ba11c930affe7ddee3661131548739fdf035a203e0a3bb200b3'];
export function homePacket(p){
 need(p.rx===3&&p.rz===4&&p.natureSha256===A[0]&&p.waterSha256===A[1],'Home source/clearance certificate absent');
 // Exact RGH1 source-identity dry clearance from prior RGW1 BOTH-page proof 4d36449…cba1c.
 // This certificate carries no elevations, geometry, or neighbor bytes.
 const pkt=new Uint8Array(20+p.sourceBytes.length+3),d=new DataView(pkt.buffer);
 pkt.set([82,71,72,49,0,9,3,0]);d.setInt32(8,3,true);d.setInt32(12,4,true);d.setInt32(16,p.sourceBytes.length,true);
 pkt.set(p.sourceBytes,20);pkt.set([1,1,1],20+p.sourceBytes.length);return pkt;
}
let pages,home,busy=false,neighbor;
function project(p){
 return {rx:p.rx,rz:p.rz,origin:p.originCm.map(Number),heights:p.localPositionsCm.slice(),indices:p.triangles.slice(),
  nature:p.natureSha256,water:p.waterSha256};
}
self.onmessage=async({data:{id,k}})=>{
 try{
  need(!busy,'Overlapping region generation');busy=true;let p,packet;
  if(k==='home'){
   need(!home,'Repeated home');let r=await fetch('./nature.wasm');need(r.ok,'A03 WASM');pages=await openGroundRegions(new Uint8Array(await r.arrayBuffer()));
   p=home=await pages.request(3,4);packet=homePacket(home);
  }else if(k==='neighbor'){
   need(home&&!neighbor,'Neighbor sequencing');p=await pages.request(4,4);
   need(p.natureSha256===B[0]&&p.waterSha256===B[1]&&verifyGroundSeam(home,p)===41,'Neighbor exact seam');
   packet=compileTrustedPair(home,p,0,9,3).packet;
   need(await hash(packet)==='4d3644913ef819f988d745296d8712e29523dbb45df59cb1e3263f48880cba1c','Actual generated pair differs from RGW1');neighbor=true;
  }else throw Error('Unknown request');
  const page=project(p);self.postMessage({id,packet,page},[packet.buffer,page.heights.buffer,page.indices.buffer]);
 }catch(e){self.postMessage({id,error:String(e)});}finally{busy=false;}
};
