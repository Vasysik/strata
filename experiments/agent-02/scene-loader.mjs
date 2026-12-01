// Fetch staged same-world producer bytes relative to the manifest URL.
// A10 can use this loader or call createRenderer with the same typed scene spec.
export async function loadScene(url, signal) {
    const base=new URL(url,location.href);
    const get=async(path,max)=>{
        const u=new URL(path,base);
        if(u.origin!==base.origin||!u.pathname.startsWith(new URL(".",base).pathname))throw Error("Scene resource outside package");
        const response=await fetch(u,{signal});
        if(!response.ok)throw Error("HTTP "+response.status+" "+u.pathname);
        const reader=response.body.getReader(), parts=[];let size=0;
        try{
            for(;;){
                const {done,value}=await reader.read();if(done)break;
                size+=value.length;if(size>max)throw Error("Scene resource budget");
                parts.push(value);
            }
        }finally{await reader.cancel();reader.releaseLock();}
        const b=new Uint8Array(size);let offset=0;
        for(const p of parts){b.set(p,offset);offset+=p.length;}
        return b;
    };
    const meta=JSON.parse(new TextDecoder().decode(await get(base.href,2_000_000)));
    if(meta.schema!=="strata-a02-s1-scene-v1"||!Array.isArray(meta.records)||meta.records.length>64)throw Error("Scene manifest schema");
    if(meta.atlas.worldId!==meta.worldId||!meta.records.some(r=>r.kind===4&&r.sourceHash===meta.atlas.sourceHash))throw Error("Atlas world/building source mismatch");
    const manifest=await get(meta.manifest,160);
    let used=0;const records=[];
    for(const entry of meta.records){
        const bytes=await get(entry.path,8_000_000-used);used+=bytes.length;
        records.push({kind:entry.kind,sourceHash:entry.sourceHash,bytes});
    }
    const atlas={...meta.atlas,albedo:await get(meta.atlas.albedo,332928),roughness:await get(meta.atlas.roughness,83232)};
    return {scene:{worldId:meta.worldId,manifest,records,atlas},camera:meta.camera,meta};
}
