// A03 exact provider; only scheduling, private bounded cache and transfers here.
export const NATURE_CONTEXT='79dca800f5b26597ecb39b7cc487d525a1154a1d662cb798856e8cb0e8b7c17d';
export const NATURE_WASM_SHA='80174742bf496cb80bb8f68145cf5d065a20ca96835281ef83cb5d2eb1895fa5';
export const tileKey=(rx,rz,level)=>`${level}:${rx}:${rz}`;
export const span=level=>400000*4**level;
export function validRegion(rx,rz,level){return Number.isSafeInteger(rx)&&Number.isSafeInteger(rz)&&Number.isInteger(level)&&level>=0&&level<=2&&Math.abs(rx)<=2147483647&&Math.abs(rz)<=2147483647;}
export async function makeRegionCache(openNatureRegions,wasm,{maxTiles=24,maxBytes=16*1024*1024}={}){
 if(!Number.isInteger(maxTiles)||maxTiles<1||maxTiles>64||!Number.isInteger(maxBytes)||maxBytes<100000||maxBytes>32*1024*1024)throw Error('cache budget');
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',wasm)),x=>x.toString(16).padStart(2,'0')).join('');
 if(digest!==NATURE_WASM_SHA)throw Error('nature WASM digest mismatch');
 const provider=await openNatureRegions(wasm,Uint8Array.from({length:32},(_,i)=>i),NATURE_CONTEXT);
 const cache=new Map();let bytes=0,peakBytes=0,generated=0,hits=0,evictions=0;
 function get(rx,rz,level){
  if(!validRegion(rx,rz,level))throw Error('region coordinate');
  const key=tileKey(rx,rz,level);let r=cache.get(key);
  if(r){cache.delete(key);cache.set(key,r);hits++;}
  else{
   const t=provider.region(rx,rz,level);
   const size=t.bytes.length+(t.waterBytes?.length??0);
   if(size>maxBytes)throw Error('single region exceeds cache budget');
   while(cache.size>=maxTiles||bytes+size>maxBytes){const k=cache.keys().next().value;bytes-=cache.get(k).size;cache.delete(k);evictions++;}
   r={bytes:t.bytes,water:t.waterBytes,size};cache.set(key,r);bytes+=size;generated++;peakBytes=Math.max(peakBytes,bytes);
  }
  // Transfer only copies, never the canonical cached bytes or WASM memory.
  return {rx,rz,level,key,context:NATURE_CONTEXT,bytes:r.bytes.slice(),water:r.water?.slice()??null};
 }
 return Object.freeze({get,stats:()=>({tiles:cache.size,bytes,peakBytes,generated,hits,evictions,maxTiles,maxBytes})});
}
export function decodeRegion(t){
 const {rx,rz,level,bytes,water,context}=t;
 if(!validRegion(rx,rz,level)||context!==NATURE_CONTEXT||!(bytes instanceof Uint8Array)||bytes.length!==53860)throw Error('invalid region');
 const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),step=10000*4**level;
 const hx=Array.from(bytes.subarray(8,40),b=>b.toString(16).padStart(2,'0')).join('');
 if(new TextDecoder().decode(bytes.subarray(0,8))!=='STRNATD1'||hx!==context||v.getUint8(40)!==level||v.getUint16(42,true)!==41||v.getUint16(64,true)!==32||v.getUint32(60,true)!==step||v.getBigInt64(44,true)!==BigInt(rx)*40n*BigInt(step)||v.getBigInt64(52,true)!==BigInt(rz)*40n*BigInt(step))throw Error('region header');
 if((level===0)!==(water instanceof Uint8Array)||water?.length>4000000)throw Error('water coverage');
 const heights=new Int32Array(1681),kinds=new Uint8Array(1681),flags=new Uint8Array(1681);
 for(let i=0;i<1681;i++){const o=68+32*i;heights[i]=v.getInt32(o,true);kinds[i]=v.getUint8(o+30);flags[i]=v.getUint8(o+31);}
 return {heights,kinds,flags,water:water?JSON.parse(new TextDecoder().decode(water)):null};
}
