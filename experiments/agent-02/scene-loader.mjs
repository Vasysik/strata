// Fetch staged same-world producer bytes relative to the manifest URL.
// A10 can use this loader or call createRenderer with the same typed scene spec.
export async function loadScene(url, signal) {
    const base=new URL(url,location.href);
    const get=async(path,max)=>{
        const u=new URL(path,base);
        if(u.origin!==base.origin||!u.pathname.startsWith(new URL(".",base).pathname))throw Error("Scene resource outside package");
        const response=await fetch(u,{signal,redirect:"error"});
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
    if(!["strata-a02-s1-scene-v1","strata-a02-dev-city-scene-v1"].includes(meta.schema)||!Array.isArray(meta.records)||meta.records.length<1||meta.records.length>(meta.development?96:64))throw Error("Scene manifest schema");
    const dev=meta.schema==="strata-a02-dev-city-scene-v1";
    if(dev!==!!meta.development)throw Error("Explicit development scene schema required");
    const manifest=await get(meta.manifest,160);
    let used=0;const records=[],maxScene=dev?12_000_000:8_000_000;
    const record=async path=>{const b=await get(path,Math.min(8_000_000,maxScene-used));used+=b.length;return b;};
    for(const entry of meta.records){
        const bytes=await record(entry.path);
        const source=entry.source?{...entry.source,bytes:await record(entry.source.path)}:undefined;
        records.push({...entry,bytes,source});
    }
    const page=async a=>({...a,albedo:await get(a.albedo,332928),roughness:await get(a.roughness,83232)});
    const atlas=await page(meta.atlas);
    const pages=meta.materialPages??[];
    if(!Array.isArray(pages)||pages.length>=32)throw Error("Material page budget");
    const materialPages=[];for(const a of pages)materialPages.push(await page(a));
    let development;
    if(dev){
        const d=meta.development,colliders=[];
        if(!Array.isArray(d.colliders??[])||(d.colliders??[]).length>65536)throw Error("Collider budget");
        for(const c of d.colliders??[])colliders.push({...c,bytes:await record(c.path)});
        development={...d,context:await get(d.context,232),wasm:await get(d.wasm,16*1024*1024),colliders};
    }
    const roadSurface=meta.roadSurface?{...meta.roadSurface,bytes:await record(meta.roadSurface.path)}:undefined;
    return {scene:{worldId:meta.worldId,manifest,records,atlas,materialPages,development,roadSurface},camera:meta.camera,meta};
}
