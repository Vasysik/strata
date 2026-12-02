// Temporary read-only C1 projection. No canonical record encoder.
// Hash exact producer bytes using the standard Web Crypto SHA-256 API.
const enc = new TextEncoder();
const MAX = 8_000_000;
export const MAX_MATERIAL_PAGES=32;
export const DEV_SCENE_BYTES=12_000_000, DEV_SCENE_RANGES=96;
const HEX = /^[0-9a-f]{64}$/;
export function unhex(s) {
    if (typeof s !== "string" || !HEX.test(s)) throw Error("Invalid 32-byte ID");
    return Uint8Array.from(s.match(/../g), x => parseInt(x, 16));
}
export function hex(b) {
    return Array.from(b, x => x.toString(16).padStart(2, "0")).join("");
}
function bytes(b, max = MAX) {
    if (!(b instanceof Uint8Array) || b.length > max) throw Error("Invalid byte buffer");
    return b.slice();
}
function concat(...xs) {
    const b = new Uint8Array(xs.reduce((n, x) => n + x.length, 0));
    let offset = 0;
    for (const x of xs) { b.set(x, offset); offset += x.length; }
    return b;
}
export async function sha(b) {
    return hex(new Uint8Array(await crypto.subtle.digest("SHA-256", b)));
}
export async function domainHash(domain, ...body) {
    return sha(concat(enc.encode(domain), Uint8Array.of(0), ...body));
}
export async function verifyManifest(input, expected) {
    const b = bytes(input, 160);
    if (b.length !== 160 || new TextDecoder().decode(b.subarray(0, 8)) !== "STRATAC1") throw Error("Invalid manifest");
    const v = new DataView(b.buffer);
    for (const [offset, value] of [[8,1],[10,0],[12,1],[14,0]]) {
        if (v.getUint16(offset,true) !== value) throw Error("Manifest version");
    }
    for (const [lo, hi] of [[16,32],[64,96],[96,128]]) {
        if (!b.subarray(lo,hi).some(Boolean)) throw Error("Manifest zero commitment");
    }
    const l=v.getBigInt64(128,true), h=v.getBigInt64(136,true), epoch=v.getUint32(152,true);
    if(l<1n||l>1000000000000n||h<1n||h>10000000n||v.getUint32(144,true)!==400000||
       v.getUint32(148,true)!==10000||epoch<1||epoch>1000000||!v.getUint32(156,true))throw Error("Manifest bounds");
    const worldId=await domainHash("STRATA/world/C1",b);
    if(worldId!==expected)throw Error("WorldId mismatch");
    return {worldId,l,h,epoch};
}
function checkPrefix(b, worldId) {
    if(b.length<34||b[0]!==1||b[1]!==0||hex(b.subarray(2,34))!==worldId)throw Error("Record WorldId/version mismatch");
}
async function sourceRecord(kind, b, expected, worldId) {
    if(kind!==4&&kind!==10)throw Error("Unsupported source record kind");
    checkPrefix(b,worldId);
    if(await domainHash("STRATA/record/C1",Uint8Array.of(kind,0),b)!==expected)throw Error("source_hash mismatch");
}
function readGPU(w, length) {
    if(length<32||length>MAX)throw Error("Rust rejected producer record");
    const b=new Uint8Array(w.memory.buffer,w.render_output(),length).slice();
    const d=new DataView(b.buffer), n=d.getUint32(0,true);
    if(n<1||n>64)throw Error("Invalid projected batch count");
    let offset=4;const out=[];
    for(let i=0;i<n;i++){
        if(offset+28>length)throw Error("Truncated render packet");
        const origin=[0,8,16].map(k=>d.getBigInt64(offset+k,true));
        const count=d.getUint32(offset+24,true);offset+=28;
        if(!count||count%21||count>2_000_000||offset+count*4>length)throw Error("Invalid render packet");
        const data=new Float32Array(count);
        for(let j=0;j<count;j++)data[j]=d.getFloat32(offset+j*4,true);
        offset+=count*4;
        if(!data.every(Number.isFinite))throw Error("Nonfinite projection");
        out.push({origin,data});
    }
    if(offset!==length)throw Error("Trailing projected bytes");
    return out;
}
// Tile-local 1m repeat phase: integer modulo before conversion to float.
export function worldUvPhase(origin) {
    return origin.map(v=>Number((v%100n+100n)%100n)*.01);
}
// The only schema-2 admission is A01's exact compiled codec. The C1 source
// terrain manifest stays intact; the development context is never a WorldId.
const DEV_WASM = new Set(["1c04be667180dd9c9c99169aae6cf8790459f54ba4c3a712a999924e6152bcc6","1e102a664c390d337d06d207b04600d5addd2c349e55137dc430a7c8e6742fd9"]);
export async function openDevelopmentAdmission(spec, sourceManifest){
    const d=spec.development;
    if(!d||spec.worldId!==d.contextId||!HEX.test(d.contextId)||!HEX.test(d.sourceWorldId)||d.contextId===d.sourceWorldId)throw Error("Development context identity");
    const context=bytes(d.context,232),wasm=bytes(d.wasm,16*1024*1024);
    if(context.length!==232||new TextDecoder().decode(context.subarray(0,8))!=="STRDEV01"||
       !context.subarray(8,168).every((v,i)=>v===sourceManifest[i])||!DEV_WASM.has(await sha(wasm)))throw Error("Development descriptor/codec pin");
    const source=await verifyManifest(sourceManifest,d.sourceWorldId);
    const {openDevelopmentArchitecture}=await import("./development.mjs");
    const codec=await openDevelopmentArchitecture(wasm,{context,contextId:d.contextId});
    return {codec,manifest:{...source,worldId:d.contextId,contextId:d.contextId,terrainWorldId:d.sourceWorldId,domain:"DEV-CITY-v1",canonicalWorld:false}};
}
export async function projectDevelopmentMesh(w,codec,manifest,entry){
    if(entry.kind!==6||entry.schema!==2||entry.source?.kind!==4||entry.source.schema!==2||!HEX.test(entry.meshHash))throw Error("Development mesh schema/source");
    const plan=bytes(entry.source.bytes),mesh=bytes(entry.bytes),hash=unhex(entry.sourceHash);
    codec.verifyPlan(entry.sourceHash,plan);
    codec.verifyMesh(entry.meshHash,plan,mesh);
    if(mesh.length<107||hex(mesh.subarray(50,82))!==entry.sourceHash||await domainHash("STRATA/record/DEV-CITY-v1",Uint8Array.of(6,0),mesh)!==entry.meshHash)throw Error("Development mesh hash/source");
    if(entry.near!==false&&mesh[106]!==0)throw Error("Near mesh must be LOD0");
    const packet=concat(unhex(manifest.contextId),hash,new Uint8Array(32),mesh);
    const ptr=w.render_input(packet.length);if(!ptr)throw Error("Rust input budget");
    new Uint8Array(w.memory.buffer,ptr,packet.length).set(packet);
    return readGPU(w,w.render_project_development_mesh(manifest.l,manifest.h));
}
async function atlasPage(a,manifest,plans,terrainOnly){
    if(!a||a.worldId!==manifest.worldId)throw Error("Atlas context mismatch");
    const scope=a.sourceHashes??[a.sourceHash];
    if(!Array.isArray(scope)||new Set(scope).size!==scope.length||scope.some(h=>typeof h!=="string"||!HEX.test(h))||plans.some(h=>!scope.includes(h)))throw Error("Atlas source_hash mismatch");
    if(terrainOnly){
        if(a.scope!=="terrain-v1"||scope.length!==0||a.terrainWorldId!==(manifest.terrainWorldId??manifest.worldId)||!HEX.test(a.provenanceSha256))throw Error("Explicit terrain atlas provenance required");
    }else if(scope.length>1&&a.scope!=="district-v1")throw Error("District atlas requires explicit producer scope");
    if(manifest.domain&&a.canonicalWorld!==false)throw Error("Development atlas must be noncanonical");
    const albedo=bytes(a.albedo,332928),roughness=bytes(a.roughness,83232),row=a.row;
    if(albedo.length!==332928||roughness.length!==83232||![0,1,2].includes(row)||await sha(albedo)!==a.albedoSha256||await sha(roughness)!==a.roughnessSha256)throw Error("Invalid A06 atlas/digest");
    return {albedo,roughness,row,albedoSha256:a.albedoSha256,roughnessSha256:a.roughnessSha256};
}
export async function projectScene(w, spec) {
    if(!spec||!Array.isArray(spec.records)||spec.records.length<1||spec.records.length>(spec.development?DEV_SCENE_RANGES:64))throw Error("Invalid scene records");
    const maxScene=spec.development?DEV_SCENE_BYTES:MAX,maxRanges=spec.development?DEV_SCENE_RANGES:64;
    const sourceManifest=bytes(spec.manifest,160);
    let codec;
    try{
    let manifest;
    if(spec.development){const admission=await openDevelopmentAdmission(spec,sourceManifest);({codec,manifest}=admission);}
    else{
        if(new TextDecoder().decode(sourceManifest.subarray(16,32))==="STRATA-CITY-DEV1")throw Error("Development context requires explicit codec");
        manifest=await verifyManifest(sourceManifest,spec.worldId);
    }
    const plans=[...new Set(spec.records.filter(r=>r.kind===4||(r.kind===6&&r.source?.kind===4)).map(r=>r.sourceHash))].sort();
    const extra=spec.materialPages??[];
    if(!Array.isArray(extra)||extra.length>=MAX_MATERIAL_PAGES)throw Error("Material page budget");
    // Primary atlas can serve all legacy ranges, or explicit natural terrain.
    // Extra pages bind exact independent plan hashes, never a fake building.
    const pageBindings=new Map(),pages=[];
    const separate=extra.length>0;
    const atlas=await atlasPage(spec.atlas,manifest,separate?[]:plans,separate||!plans.length);
    for(const a of extra){
        const scope=a.sourceHashes??[a.sourceHash];
        if(!Array.isArray(scope)||!scope.length)throw Error("Empty building material scope");
        for(const h of scope){if(!plans.includes(h)||pageBindings.has(h))throw Error("Duplicate/foreign material plan");pageBindings.set(h,pages.length+1);}
        pages.push(await atlasPage(a,manifest,scope,false));
    }
    if(separate&&plans.some(h=>!pageBindings.has(h)))throw Error("Missing building material page");
    if(manifest.domain&&plans.length&&!separate)throw Error("Development buildings require explicit material pages");
    if(pages.length)atlas.pages=pages;
    const chunks=[],parts=[],seen=new Set(),tileChunks=new Set(),planBytes=new Map(),terrainRecords=new Map();let floats=0,inputBytes=0;
    for(const entry of spec.records){
        const b=bytes(entry.bytes),hash=unhex(entry.sourceHash),dev=entry.schema===2;
        const near=entry.near!==false,lod=entry.renderLod??0;
        if(![0,1].includes(lod)||(lod!==0&&(entry.kind!==10||near)))throw Error("Invalid render-only LOD");
        inputBytes+=b.length;if(inputBytes>maxScene)throw Error("Scene input budget");
        let result;
        if(dev){
            if(!codec)throw Error("Development mesh in C1 scene");
            const s=bytes(entry.source?.bytes);
            inputBytes+=s.length;if(inputBytes>maxScene)throw Error("Scene input budget");
            planBytes.set(entry.sourceHash,s);
            result=await projectDevelopmentMesh(w,codec,manifest,entry);
        }else{
            if(entry.schema!==undefined&&entry.schema!==1)throw Error("Unknown render schema");
            if(codec&&entry.kind!==10)throw Error("C1 architecture in development context");
            const world=manifest.terrainWorldId??manifest.worldId;
            checkPrefix(b,world);
            if(entry.kind===6){
                const s=bytes(entry.source?.bytes);
                inputBytes+=s.length;if(inputBytes>maxScene)throw Error("Scene input budget");
                await sourceRecord(entry.source.kind,s,entry.sourceHash,world);
                if(b.length<107||hex(b.subarray(50,82))!==entry.sourceHash)throw Error("MeshBatch source_hash mismatch");
            }else await sourceRecord(entry.kind,b,entry.sourceHash,world);
            let component=new Uint8Array(32);
            if(entry.kind===10){
                const dv=new DataView(b.buffer),key=[dv.getBigInt64(34,true),dv.getBigInt64(42,true)].join(",");
                if(b.length!==1057||dv.getUint32(50,true)>manifest.epoch||codec&&(dv.getUint32(50,true)!==manifest.epoch||dv.getUint8(54)!==0))throw Error("TerrainTile length/epoch/layer");
                if(tileChunks.has(key))throw Error("Duplicate terrain chunk");
                tileChunks.add(key);
                terrainRecords.set(entry.sourceHash,b);
                component=unhex(await domainHash("STRATA/chunk/C1",unhex(world),b.subarray(34,50)));
            }
            const packet=concat(unhex(world),hash,component,b);
            const ptr=w.render_input(packet.length);if(!ptr)throw Error("Rust input budget");
            new Uint8Array(w.memory.buffer,ptr,packet.length).set(packet);
            result=readGPU(w,lod===0?w.render_project(entry.kind,manifest.l,manifest.h):w.render_project_lod(entry.kind,manifest.l,manifest.h,lod));
        }
        for(const {origin,data} of result){
            const id=dev?"DEV-CITY-v1:"+entry.meshHash:entry.sourceHash+":"+origin.join(",");
            if(seen.has(id))throw Error("Duplicate source/chunk");
            seen.add(id);
            if(chunks.length>=maxRanges||(floats+data.length)*4>maxScene)throw Error("Scene GPU mesh budget");
            const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
            for(let i=0;i<data.length;i+=7)for(let k=0;k<3;k++){
                min[k]=Math.min(min[k],data[i+k]);max[k]=Math.max(max[k],data[i+k]);
            }
            chunks.push({slot:chunks.length,first:floats/7,count:data.length/7,origin,min,max,kind:entry.kind===6?entry.source.kind:entry.kind,sourceHash:entry.sourceHash,near,materialPage:pageBindings.get(entry.sourceHash)??0,...(dev?{schema:2,meshHash:entry.meshHash,chunk:[new DataView(b.buffer).getBigInt64(34,true),new DataView(b.buffer).getBigInt64(42,true)].map(String),part:entry.part??null}:{} )});
            parts.push(data);floats+=data.length;
        }
    }
    if(spec.roadSurface){
        if(!codec)throw Error("Road receipt requires explicit development context");
        const {projectRoadSurface}=await import("./road-surface.mjs");
        const raw=bytes(spec.roadSurface.bytes,2_000_000);
        inputBytes+=raw.length;if(inputBytes>maxScene)throw Error("Scene input budget");
        if(spec.roadSurface.contextId!==manifest.contextId||spec.roadSurface.sourceWorldId!==manifest.terrainWorldId||!HEX.test(spec.roadSurface.sha256)||await sha(raw)!==spec.roadSurface.sha256)throw Error("Road source receipt");
        const road=projectRoadSurface(raw,terrainRecords);
        for(const c of road){
            if(chunks.length>=maxRanges||(floats+c.data.length)*4>maxScene)throw Error("Scene GPU mesh budget");
            chunks.push({slot:chunks.length,first:floats/7,count:c.data.length/7,origin:c.origin,min:c.min,max:c.max,kind:"road",domain:"A03-road-surface-v1",sourceHash:spec.roadSurface.sha256,terrainHash:c.terrainHash,near:false,materialPage:0});
            parts.push(c.data);floats+=c.data.length;
        }
    }
    if(codec){
        const colliders=spec.development.colliders??[];
        if(!Array.isArray(colliders)||colliders.length>65536)throw Error("Development collider budget");
        const seenColliders=new Set();
        for(const c of colliders){
            const plan=planBytes.get(c.sourceHash),raw=bytes(c.bytes);
            inputBytes+=raw.length;
            if(inputBytes>maxScene||!plan||c.kind!==7||c.schema!==2||!HEX.test(c.colliderHash)||seenColliders.has(c.colliderHash))throw Error("Development collider source/budget");
            codec.verifyCollider(c.colliderHash,plan,raw);seenColliders.add(c.colliderHash);
        }
    }
    const verts=new Float32Array(floats);let off=0;
    for(const data of parts){verts.set(data,off);off+=data.length;}
    return {manifest,verts,chunks,atlas,sourceHashes:[...new Set(spec.records.map(x=>x.sourceHash))]};
    }finally{codec?.close();}
}
