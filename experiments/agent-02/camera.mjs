// Render-only adapter from A07 cameraSnapshot().eye (local meters) to
// C1 absolute eye cm. A10 supplies look angles; never integrate physics here.
export function cameraFromA07(worldId, frameOriginCm, snapshot, yawCd, pitchCd){
    if(typeof worldId!=="string"||!/^[0-9a-f]{64}$/.test(worldId)||!Array.isArray(frameOriginCm)||frameOriginCm.length!==3||
       !Array.isArray(snapshot?.eye)||snapshot.eye.length!==3||!Number.isInteger(yawCd)||yawCd < -18000||yawCd>=18000||
       !Number.isInteger(pitchCd)||pitchCd < -9000||pitchCd>9000)throw Error("Invalid A07 camera handoff");
    const origin=frameOriginCm.map(v=>{
        if(typeof v==="bigint")return v;
        if(typeof v==="number"&&Number.isSafeInteger(v))return BigInt(v);
        if(typeof v==="string"&&/^-?[0-9]{1,14}$/.test(v))return BigInt(v);
        throw Error("Invalid frame origin");
    });
    const eyeCm=snapshot.eye.map((m,i)=>{
        if(typeof m!=="number"||!Number.isFinite(m)||Math.abs(m)>10000)throw Error("Invalid local eye");
        // ties-even for render-only local quantization
        const v=m*100,lo=Math.floor(v),fraction=v-lo;
        return origin[i]+BigInt(fraction===.5?(lo%2===0?lo:lo+1):Math.round(v));
    });
    return {worldId,eyeCm,yawCd,pitchCd};
}
