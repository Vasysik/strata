// Transport declarations are independently pinned to A07 HCL1 input bytes.
import {exactRead,sha} from './successor-agc2-source.mjs';
export const HCL_SHA='ed5deaa05b2e98b1f1ec97836a7096b62db6ddfd47d1ae72a9ee302a9db69662';
export const HCL_WORLD='c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f';
export const HCL_CTX='93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0';
export const CUT='c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9';
export const LOWER='0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b';
export const UPPER='fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305';
const MAN='f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1';
const CARRIER='67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c';
const TILES=[
 ['-10,5','f4a7387e7b0616d0f3fd74660c54b7d57bc231898aa4fc8ebce3b77c6ac9b763','5e9f82dc7845668ca3920a14cad85b045129a9f94d68ea30559b6084114cfd72'],
 ['-9,4','e599c8768214362c58ffbda39968b3eaea0e769c69d80b592657e425d3f4b313','5de1df37d5db16bde0f344835aff0e0fc002a86680ddfa798e8f164b89e02ea1'],
 ['-9,5','577e456314a7a44383b0b921379387493e94be938a4e4a1cec9e7a8c15c2df01','3ec1ada9ddba26a28d8d2799131fc21f4364e3386d9bb6ee0cf2ab254e6c01ae'],
 ['-8,5','9f830810983a70a2905e372289be7fc2b1e1e09ee882bf92b1af8c5b22aa2b4e','6cd3687e149243cf2e3f8346c1edc702aff931f850b802c0d74b5343d3d660e8']
];
const need=(v,m)=>{if(!v)throw Error(m);};
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
export async function fetchHillside(url,fetchAsset){
 need(url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname),'Hillside local DEV only');
 const get=(f,n,h)=>exactRead(new URL('./successor-input/'+f,url),n,h,{fetchAsset});
 const [carrier,cut,lower,upper,physics]=await Promise.all([
  get('dev-terrain.json',100000,CARRIER),get('hillside-cut.json',128*1024,CUT),get('hillside-lower.json',128*1024,LOWER),
  get('hillside-upper.json',128*1024,UPPER),get('hcl1.wasm',16*1024*1024,HCL_SHA)]);
 const data=parse(carrier),manifest=b64(data.manifest_b64);
 need(manifest.length===160&&await sha(manifest)===MAN&&data.experimental_source_world_id===HCL_WORLD,'Exact original hillside manifest required');
 const tiles=[];
 for(const [key,h,sourceHash] of TILES){
  const r=data.chunks.find(c=>c.chunk.join(',')===key),bytes=b64(r.record_b64);
  need(bytes.length===1057&&await sha(bytes)===h&&r.c1_record_hash===sourceHash,'Original exact hillside terrain tile mismatch');
  tiles.push({key,kind:10,schema:1,near:true,renderLod:0,sourceHash,bytes});
 }
 return {cut,lower,upper,physics,manifest,tiles,objects:[parse(cut),parse(lower),parse(upper)]};
}
export function hcl1Packet(input,revision){
 const parts=[input.manifest,...input.tiles.map(t=>t.bytes),input.cut,input.lower,input.upper];
 const n=parts.reduce((s,b)=>s+4+b.byteLength,8);
 need(parts.length===8&&n<=256*1024&&Number.isInteger(revision)&&revision>=1&&revision<=0xffffffff,'Wrong HCL1 packet bound');
 const b=new Uint8Array(n),v=new DataView(b.buffer);b.set([72,67,76,49]);
 v.setUint32(4,revision,true);
 let at=8;for(const p of parts){v.setUint32(at,p.length,true);b.set(p,at+4);at+=4+p.length;}
 return b;
}
export function verifyHcl1(read){
 for(const [n,v] of [[8,1],[9,-9],[10,94],[11,5],[12,1],[13,230],[14,28],[15,14],[16,0]])
  need(read(n)===v,'HCL1 sealed edited terrain structure disagreement');
}
