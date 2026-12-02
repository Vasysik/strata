// Candidate-only map data API; caller owns viewport scheduling/cache.
// A01/A10 can use this in their map worker. No renderer or alternate game.
export async function openNatureRegions(wasmBytes, seed, expectedContext) {
    if (!(seed instanceof Uint8Array) || seed.length!==32 || !/^[0-9a-f]{64}$/.test(expectedContext)) throw Error("nature identity");
    const {instance}=await WebAssembly.instantiate(wasmBytes,{});
    const e=instance.exports, d=new DataView(seed.buffer,seed.byteOffset,32);
    const words=Array.from({length:8},(_,i)=>d.getUint32(i*4,true));
    const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
    return Object.freeze({region(rx,rz,level=0){
        if(!Number.isInteger(rx)||!Number.isInteger(rz)||rx< -2147483648||rx>2147483647||rz< -2147483648||rz>2147483647||!Number.isInteger(level)||level<0||level>2)throw Error("nature request");
        if(e.a03_region(rx,rz,level,...words)!==0)throw Error("nature bounds");
        const len=e.a03_region_len(),ptr=e.a03_region_ptr();
        if(len!==68+41*41*32||ptr<0||ptr+len>e.memory.buffer.byteLength)throw Error("nature bytes");
        const bytes=new Uint8Array(e.memory.buffer,ptr,len).slice(),v=new DataView(bytes.buffer);
        if(new TextDecoder().decode(bytes.subarray(0,8))!=="STRNATD1"||hex(bytes.subarray(8,40))!==expectedContext||v.getUint8(40)!==level||v.getUint16(42,true)!==41||v.getUint16(64,true)!==32)throw Error("nature context");
        const step=v.getUint32(60,true), x=v.getBigInt64(44,true),z=v.getBigInt64(52,true);
        if(step!==10000*4**level||x!==BigInt(rx)*40n*BigInt(step)||z!==BigInt(rz)*40n*BigInt(step))throw Error("nature coordinates");
        const wp=e.a03_water_ptr(),wl=e.a03_water_len();
        if(wp<0||wl<0||wl>4_000_000||wp+wl>e.memory.buffer.byteLength||(level===0)!==(wl>0))throw Error("nature water geometry");
        const waterBytes=wl?new Uint8Array(e.memory.buffer,wp,wl).slice():null;
        return {bytes,waterBytes,context:expectedContext,level,originCm:[x,z],stepCm:step,side:41,cell(i){
            if(!Number.isInteger(i)||i<0||i>=1681)throw Error("sample index");
            const o=68+i*32,w=v.getInt32(o+4,true);
            return {heightCm:v.getInt32(o,true),waterCm:w===-2147483648?null:w,flow:v.getUint32(o+8,true),slope:v.getUint16(o+12,true),moisture:v.getUint16(o+14,true),floodRisk:v.getUint16(o+16,true),suitability:v.getUint16(o+18,true),rain:v.getUint16(o+20,true),channelWidthCm:v.getUint16(o+22,true),soil:v.getUint16(o+24,true),resource:v.getUint16(o+26,true),downstream:[v.getInt8(o+28),v.getInt8(o+29)],kind:v.getUint8(o+30),flags:v.getUint8(o+31)};
        }};
    }});
}
