// Temporary read-only C1 projection. No canonical record encoder.
// Hash exact producer bytes using the standard Web Crypto SHA-256 API.
const enc = new TextEncoder();
const MAX = 8_000_000;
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
export async function projectScene(w, spec) {
    if(!spec||!Array.isArray(spec.records)||spec.records.length<1||spec.records.length>64)throw Error("Invalid scene records");
    const manifest=await verifyManifest(spec.manifest,spec.worldId);
    const plans=[...new Set(spec.records.filter(r=>r.kind===4||(r.kind===6&&r.source?.kind===4)).map(r=>r.sourceHash))].sort();
    const scope=spec.atlas?.sourceHashes??[spec.atlas?.sourceHash];
    if(spec.atlas?.worldId!==manifest.worldId||!plans.length||!Array.isArray(scope)||
       new Set(scope).size!==scope.length||scope.some(h=>typeof h!=="string"||!HEX.test(h))||
       plans.some(h=>!scope.includes(h)))throw Error("Atlas WorldId/source_hash mismatch");
    if(scope.length>1&&spec.atlas?.scope!=="district-v1")throw Error("District atlas requires explicit producer scope");
    const albedo=bytes(spec.atlas?.albedo,332928),roughness=bytes(spec.atlas?.roughness,83232),row=spec.atlas?.row;
    if(albedo.length!==332928||roughness.length!==83232||![0,1,2].includes(row))throw Error("Invalid A06 atlas");
    // Atlas is visual-only; pin generated producer bytes, not a world commitment.
    if(await sha(albedo)!==spec.atlas.albedoSha256||await sha(roughness)!==spec.atlas.roughnessSha256)throw Error("Atlas digest mismatch");
    const chunks=[],parts=[],seen=new Set(),tileChunks=new Set();let floats=0,inputBytes=0;
    for(const entry of spec.records){
        const b=bytes(entry.bytes), hash=unhex(entry.sourceHash);
        checkPrefix(b,manifest.worldId);inputBytes+=b.length;
        if(inputBytes>MAX)throw Error("Scene input budget");
        if(entry.kind===6){
            const s=bytes(entry.source?.bytes);
            inputBytes+=s.length;if(inputBytes>MAX)throw Error("Scene input budget");
            await sourceRecord(entry.source.kind,s,entry.sourceHash,manifest.worldId);
            if(b.length<107||hex(b.subarray(50,82))!==entry.sourceHash)throw Error("MeshBatch source_hash mismatch");
        }else{
            await sourceRecord(entry.kind,b,entry.sourceHash,manifest.worldId);
        }
        let component=new Uint8Array(32);
        if(entry.kind===10){
            if(b.length!==1057||new DataView(b.buffer).getUint32(50,true)>manifest.epoch)throw Error("TerrainTile length/epoch");
            const dv=new DataView(b.buffer),key=[dv.getBigInt64(34,true),dv.getBigInt64(42,true)].join(",");
            if(tileChunks.has(key))throw Error("Duplicate terrain chunk");
            tileChunks.add(key);
            component=unhex(await domainHash("STRATA/chunk/C1",unhex(manifest.worldId),b.subarray(34,50)));
        }
        const packet=concat(unhex(manifest.worldId),hash,component,b);
        const ptr=w.render_input(packet.length);
        if(!ptr)throw Error("Rust input budget");
        new Uint8Array(w.memory.buffer,ptr,packet.length).set(packet);
        const lod=entry.renderLod??0;
        if(![0,1].includes(lod)||(lod!==0&&entry.kind!==10))throw Error("Invalid render-only LOD");
        const len=lod===0?w.render_project(entry.kind,manifest.l,manifest.h):w.render_project_lod(entry.kind,manifest.l,manifest.h,lod);
        const result=readGPU(w,len);
        for(const {origin,data} of result){
            const id=entry.sourceHash+":"+origin.join(",");
            if(seen.has(id))throw Error("Duplicate source/chunk");
            seen.add(id);
            if(chunks.length>=64||(floats+data.length)*4>MAX)throw Error("Scene GPU mesh budget");
            const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
            for(let i=0;i<data.length;i+=7)for(let k=0;k<3;k++){
                min[k]=Math.min(min[k],data[i+k]);max[k]=Math.max(max[k],data[i+k]);
            }
            chunks.push({slot:chunks.length,first:floats/7,count:data.length/7,origin,min,max,kind:entry.kind===6?entry.source.kind:entry.kind,sourceHash:entry.sourceHash});
            parts.push(data);floats+=data.length;
        }
    }
    const verts=new Float32Array(floats);let off=0;
    for(const data of parts){verts.set(data,off);off+=data.length;}
    return {manifest,verts,chunks,atlas:{albedo,roughness,row},sourceHashes:[...new Set(spec.records.map(x=>x.sourceHash))]};
}
