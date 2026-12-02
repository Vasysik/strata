// A03 page provider for the single A01 world-stream. No world/window manager or generator.
import {verifyManifest,domainHash,hex,sha} from "./records.mjs";
const TILE=1057, PAGE=25*TILE, MAX_PAGES=8, MAX_PENDING=4;
const need=(v,msg)=>{if(!v)throw Error(msg);};
const id=(l,x,z)=>[l,x,z].join(",");
const digest=/^[0-9a-f]{64}$/;
export async function openTerrainPages(base,expectedWorld,expectedCatalogSha256,{fetcher=fetch}={}){
    base=new URL(base,globalThis.location?.href);
    need(base.pathname.endsWith("/")&&!base.search&&!base.hash,"terrain base directory");
    const read=async(path,max,signal)=>{
        const url=new URL(path,base);
        need(url.origin===base.origin&&url.pathname.startsWith(base.pathname),"resource outside terrain package");
        const response=await fetcher(url,{redirect:"error",signal});
        need(response.ok&&response.body,"terrain HTTP "+response.status);
        const reader=response.body.getReader(),pieces=[];let total=0;
        try{for(;;){const {done,value}=await reader.read();if(done)break;total+=value.length;need(total<=max,"terrain resource cap");pieces.push(value);}}
        finally{await reader.cancel();reader.releaseLock();}
        const out=new Uint8Array(total);let off=0;for(const p of pieces){out.set(p,off);off+=p.length;}return out;
    };
    const rawCatalog=await read("catalog.json",2_000_000);
    need(digest.test(expectedCatalogSha256)&&await sha(rawCatalog)===expectedCatalogSha256,"independent catalog hash");
    const catalog=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(rawCatalog));
    const manifestBytes=await read("manifest.bin",160);
    const manifest=await verifyManifest(manifestBytes,expectedWorld);
    need(catalog.schema==="strata-a03-terrain-pages-v1"&&catalog.world===manifest.worldId&&catalog.epoch===manifest.epoch,"terrain identity");
    const [minX,minZ,maxX,maxZ]=catalog.bounds;
    need([minX,minZ,maxX,maxZ].every(Number.isSafeInteger)&&minX%5===0&&minZ%5===0&&maxX%5===0&&maxZ%5===0&&maxX>minX&&maxZ>minZ,"terrain bounds");
    const total=(maxX-minX)*(maxZ-minZ)*2;
    need(total<=10000&&catalog.tiles.length===total&&catalog.pages.length===total/25,"coverage cardinality");
    const tiles=new Map(),pages=new Map();
    for(const t of catalog.tiles){const [l,x,z,h,b]=t;need((l===0||l===1)&&Number.isSafeInteger(x)&&Number.isSafeInteger(z)&&x>=minX&&x<maxX&&z>=minZ&&z<maxZ&&digest.test(h)&&Number.isSafeInteger(b)&&b>=0&&!tiles.has(id(l,x,z)),"tile catalog");tiles.set(id(l,x,z),{hash:h,bound:b});}
    for(const p of catalog.pages){const [l,x,z,n,h]=p;need((l===0||l===1)&&Number.isSafeInteger(x)&&Number.isSafeInteger(z)&&x*5>=minX&&x*5<maxX&&z*5>=minZ&&z*5<maxZ&&n===PAGE&&digest.test(h)&&!pages.has(id(l,x,z)),"page catalog");pages.set(id(l,x,z),h);}
    const lod=catalog.lod;
    need(Array.isArray(lod)&&lod.length<600&&lod.length%3===0&&lod.every(x=>Number.isSafeInteger(x)&&x>=0&&x<121),"LOD indices");
    const cache=new Map(),pendingPages=new Map();let fetched=0,peak=0,peakPending=0,hits=0;
    async function page(l,px,pz){
        const key=id(l,px,pz);
        if(cache.has(key)){const b=cache.get(key);cache.delete(key);cache.set(key,b);hits++;return b;}
        if(pendingPages.has(key)){hits++;return pendingPages.get(key);}
        need(pages.has(key),"missing terrain page");
        need(pendingPages.size<MAX_PENDING,"terrain page backpressure");
        const work=Promise.resolve().then(async()=>{
            const bytes=await read("pages/"+[l,px,pz].join("_")+".bin",PAGE,AbortSignal.timeout(15000));
            need(bytes.length===PAGE&&await domainHash("STRATA/a03-page/C1",bytes)===pages.get(key),"page hash");
            while(cache.size>=MAX_PAGES)cache.delete(cache.keys().next().value);
            cache.set(key,bytes);fetched++;peak=Math.max(peak,cache.size);return bytes;
        }).finally(()=>pendingPages.delete(key));
        pendingPages.set(key,work);peakPending=Math.max(peakPending,pendingPages.size);return work;
    }
    function lookup(request){
        const {cx,cz,epoch,layer}=request;
        need(typeof cx==="bigint"&&typeof cz==="bigint"&&epoch===manifest.epoch&&(layer===0||layer===1),"terrain request");
        need(cx>=BigInt(minX)&&cx<BigInt(maxX)&&cz>=BigInt(minZ)&&cz<BigInt(maxZ),"outside generated coverage");
        const x=Number(cx),z=Number(cz),meta=tiles.get(id(layer,x,z));need(meta,"missing terrain tile");
        return {x,z,layer,meta};
    }
    const expectedHash=request=>lookup(request).meta.hash;
    async function getTile(request,{signal}={}){
        signal?.throwIfAborted();
        const {x,z,layer,meta}=lookup(request);
        const px=Math.floor(x/5),pz=Math.floor(z/5);
        const b=await page(layer,px,pz);
        signal?.throwIfAborted();
        const i=((z-pz*5)*5+x-px*5)*TILE,record=b.slice(i,i+TILE);
        need(await domainHash("STRATA/record/C1",Uint8Array.of(10,0),record)===meta.hash,"tile C1 hash");
        signal?.throwIfAborted();
        return record;
    }
    // Read-only consumer projection of already admitted A01 bytes. A01
    // remains the authoritative codec, request planner and stale-job gate.
    async function project(entry){
        const {request,hash,bytes}=entry,{x,z,layer:l,meta}=lookup(request);
        need(bytes instanceof Uint8Array&&bytes.length===TILE&&hash===meta.hash,"admitted identity");
        const record=bytes.slice();
        need(await domainHash("STRATA/record/C1",Uint8Array.of(10,0),record)===hash,"admitted digest");
        const d=new DataView(record.buffer),i64=o=>Number(d.getBigInt64(o,true));
        need(d.getUint16(0,true)===1&&hex(record.subarray(2,34))===expectedWorld&&i64(34)===x&&i64(42)===z&&d.getUint32(50,true)===manifest.epoch&&d.getUint8(54)===l&&i64(55)===x*10000&&i64(63)===0&&i64(71)===z*10000&&d.getUint32(79,true)===1000&&d.getUint32(83,true)===121,"tile projection");
        const heights=Array.from({length:121},(_,j)=>i64(87+j*8));
        need(heights.every(h=>Number.isSafeInteger(h)&&BigInt(h)>=-manifest.h&&BigInt(h)<manifest.h),"height bounds");
        return {render:{kind:10,sourceHash:meta.hash,bytes:record},physics:{worldId:expectedWorld,sourceHash:meta.hash,chunk:[x,z],origin:[x*10000,0,z*10000],epoch:manifest.epoch,layer:l,stepCm:1000,material:d.getUint16(1055,true),heights},lodBoundCm:meta.bound};
    }
    function checkSeams(ts){
        const by=new Map(ts.map(t=>[id(t.physics.layer,...t.physics.chunk),t.physics]));
        for(const t of by.values()){
            const [x,z]=t.chunk,a=t.heights,right=by.get(id(t.layer,x+1,z)),south=by.get(id(t.layer,x,z+1));
            for(let i=0;i<11;i++){need(!right||a[11*i+10]===right.heights[11*i],"east seam");need(!south||a[110+i]===south.heights[i],"south seam");}
        }
    }
    async function projectAdmitted(admitted){
        need(Array.isArray(admitted)&&admitted.length>0&&admitted.length<=289,"admitted set size");
        const ts=[];
        for(const entry of admitted)ts.push(await project(entry));
        need(new Set(ts.map(t=>id(t.physics.layer,...t.physics.chunk))).size===ts.length&&ts.every(t=>t.physics.layer===ts[0].physics.layer),"duplicate/mixed-layer near set");
        checkSeams(ts);
        return {worldId:expectedWorld,renderRecords:ts.map(t=>t.render),physicsTiles:ts.map(t=>t.physics),renderOnlyLod:{indices:lod.slice(),boundsCm:ts.map(t=>t.lodBoundCm)}};
    }
    const stats=()=>({pageCache:cache.size,pageCacheBytes:cache.size*PAGE,peakPages:peak,pendingPages:pendingPages.size,peakPendingPages:peakPending,pagesFetched:fetched,pageHits:hits});
    return Object.freeze({expectedHash,getTile,projectAdmitted,stats});
}
