// DEV adapter over the actual signed-coordinate A03 WASM, not a generator, scheduler, or C1 writer.
import {openNatureRegions} from "./nature-regions.mjs";

export const A03_CONTEXT="79dca800f5b26597ecb39b7cc487d525a1154a1d662cb798856e8cb0e8b7c17d";
const ACCEPTED_WASM=[
  "80174742bf496cb80bb8f68145cf5d065a20ca96835281ef83cb5d2eb1895fa5", // x86 release builder
  "95d75a155b797f24ec23aa593d958014ac0f52f0b79b0367be73e1e72c1726d9", // ARM release builder
];
export const REGION_CM=400000;
const STEP=10000, SIDE=41, N=SIDE*SIDE;
const hex=b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,"0")).join("");
const sha=async b=>hex(await crypto.subtle.digest("SHA-256",b));
function require(ok,msg){if(!ok)throw Error(msg);}
function regionCoord(n){return Number.isSafeInteger(n)&&n>=-2474993&&n<=2474992;}
// Source bound: abs(region*40) and abs((region+1)*40) <= 99_000_000-256.
export function regionAt(xCm,zCm){
  return [xCm,zCm].map(n=>{
    require(typeof n==="bigint","expected absolute integer centimetres (BigInt)");
    const span=BigInt(REGION_CM),q=(n-(n<0n?span-1n:0n))/span;
    require(q>=-2474993n&&q<=2474992n,"outside approved A03 near-region domain");
    return Number(q);
  });
}
function indices(){
  const out=new Uint16Array(40*40*6);let j=0;
  for(let z=0;z<40;z++)for(let x=0;x<40;x++){
    const a=z*SIDE+x,b=a+1,c=a+SIDE,d=c+1;
    // C1/A03 split b--c; Y-up positive face winding in X,Y,Z (Z forward).
    out.set([a,c,b,b,c,d],j);j+=6;
  }
  return out;
}
// Call in A10's common worker. Caller retains/evicts pages and commits physics/GPU together.
// Repeated requests can be discarded/reordered by the worker without changing any source results.
export async function openGroundRegions(wasmBytes){
  require(wasmBytes instanceof Uint8Array,"expected A03 WASM bytes");
  const code=wasmBytes.slice(),wasmSha256=await sha(code);
  require(ACCEPTED_WASM.includes(wasmSha256),"unadmitted A03 WASM");
  const src=await openNatureRegions(code,Uint8Array.from({length:32},(_,i)=>i),A03_CONTEXT);
  return Object.freeze({async request(rx,rz){
    require(regionCoord(rx)&&regionCoord(rz),"outside approved A03 near-region domain");
    const page=src.region(rx,rz,0),raw=page.bytes,water=page.waterBytes;
    const originCm=page.originCm,step=page.stepCm,vert=new Int32Array(N*3);
    const v=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
    require(page.side===SIDE&&step===STEP&&water?.byteLength>0&&raw.byteLength===68+32*N,
      "invalid level-0 payload");
    for(let i=0;i<N;i++) {
      const o=68+i*32;
      require(v.getUint8(o+30)<=4&&(v.getUint8(o+31)&16)===0,"near water absent/invalid");
      vert[i*3]=(i%SIDE)*step; vert[i*3+1]=v.getInt32(o,true); vert[i*3+2]=Math.floor(i/SIDE)*step;
    }
    const [natureSha256,waterSha256]=await Promise.all([sha(raw),sha(water)]);
    return {schema:"A03/GROUND-PAGE/DEV1",context:A03_CONTEXT,wasmSha256,rx,rz,originCm,
      natureSha256,waterSha256,sourceBytes:raw,waterBytes:water,localPositionsCm:vert,triangles:indices()};
  }});
}
// Source byte comparison includes elevation, downstream vector, flood/slope, unresolved flags etc.
// Check unmodified output immediately before accepting two residents; this is not an authenticity verifier
// for third-party data, which must be regenerated/verified at the pinned producer boundary.
export function verifyGroundSeam(a,b){
  require(a.context===A03_CONTEXT&&b.context===a.context&&a.wasmSha256===b.wasmSha256,
    "ground identities differ");
  const signedX=b.rx-a.rx,signedZ=b.rz-a.rz;
  require(Math.abs(signedX)+Math.abs(signedZ)===1,"not an orthogonal neighbor");
  if(signedX<0||signedZ<0)return verifyGroundSeam(b,a);
  const x=!!signedX;
  require(b.originCm[0]-a.originCm[0]===BigInt(x?REGION_CM:0)&&
    b.originCm[1]-a.originCm[1]===BigInt(x?0:REGION_CM),"split region origins");
  for(let j=0;j<SIDE;j++){
    const ai=x?j*SIDE+40:40*SIDE+j,bi=x?j*SIDE:j,pa=ai*3,pb=bi*3;
    for(let k=0;k<32;k++)require(a.sourceBytes[68+ai*32+k]===b.sourceBytes[68+bi*32+k],"split source edge");
    require(a.originCm[0]+BigInt(a.localPositionsCm[pa])===b.originCm[0]+BigInt(b.localPositionsCm[pb])&&
      a.originCm[1]+BigInt(a.localPositionsCm[pa+2])===b.originCm[1]+BigInt(b.localPositionsCm[pb+2])&&
      a.localPositionsCm[pa+1]===b.localPositionsCm[pb+1],"split mesh edge");
  }
  return SIDE;
}
