// Only local envelope encoding; all source records decoded and hashed by
// the pinned A01 Rust codec in strata_a07_dev_admission.wasm.
import {createScenePhysics} from "./scene.mjs";
const MAX=32*1024*1024, HEX=/^[0-9a-f]{64}$/;
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const id=x=>{need(typeof x==="string"&&HEX.test(x),"invalid source digest");return Uint8Array.from(x.match(/../g),n=>parseInt(n,16));};
function exact(a,b) {
    return Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&
        new Set(a).size===a.length&&new Set(b).size===b.length&&
        a.every(x=>b.includes(x));
}
function cm(v) {
    need(typeof v==="bigint"||(typeof v==="number"&&Number.isSafeInteger(v))||
        (typeof v==="string"&&/^-?(0|[1-9][0-9]*)$/.test(v)),"invalid exact coordinate");
    const n=BigInt(v);
    need(n>=-(1n<<63n)&&n<(1n<<63n),"i64 bounds");
    return n;
}
const key=t=>t.chunk.map(x=>cm(x).toString()).join(",");
class Packet {
    constructor(){this.bytes=new Uint8Array(4096);this.n=0;}
    room(n){
        const end=this.n+n;need(end<=MAX,"development packet capacity");
        if(end>this.bytes.length){const b=new Uint8Array(Math.min(MAX,Math.max(end,this.bytes.length*2)));b.set(this.bytes);this.bytes=b;}
        const view=new DataView(this.bytes.buffer,this.n,n);this.n=end;return view;
    }
    raw(b){need(b instanceof Uint8Array,"source bytes required");const view=this.room(b.length);new Uint8Array(view.buffer,view.byteOffset,b.length).set(b);}
    u32(v){need(Number.isInteger(v)&&v>=0&&v<=4294967295,"u32 range");this.room(4).setUint32(0,v,true);}
    i64(v){this.room(8).setBigInt64(0,cm(v),true);}
    point(v){need(Array.isArray(v)&&v.length===3,"point");v.forEach(x=>this.i64(x));}
    id(v){this.raw(id(v));}
    record(r,max){need(r.bytes instanceof Uint8Array&&r.bytes.length>0&&r.bytes.length<=max,"record limit");this.id(r.hash);this.u32(r.bytes.length);this.raw(r.bytes);}
    finish(){return this.bytes.slice(0,this.n);}
}
// catalog must be the actual staged A02 near GPU readback, not a second
// projection of the producer metadata. Both identities remain explicit.
export function packDevelopmentRequest(identity,window,catalog) {
    need(identity.canonicalWorld===false&&catalog.canonicalWorld===false&&
        identity.contextId===catalog.contextId&&identity.sourceWorld===catalog.sourceWorld&&
        identity.contextId!==identity.sourceWorld,"development context mismatch");
    need(identity.context instanceof Uint8Array&&identity.context.length===232,"descriptor length");
    need(Array.isArray(window.plans)&&window.plans.length<=64&&Array.isArray(window.tiles)&&
        window.tiles.length>0&&window.tiles.length<=64,"window capacity");
    need(exact(window.plans.map(p=>p.hash),catalog.planHashes),"GPU plan source set");
    need(catalog.tileHashes&&exact(window.tiles.map(key),Object.keys(catalog.tileHashes))&&
        window.tiles.every(t=>catalog.tileHashes[key(t)]===t.hash),"GPU terrain source set");
    const p=new Packet();
    p.raw(Uint8Array.of(68,86,65,49));p.id(identity.contextId);p.id(identity.sourceWorld);
    p.raw(identity.context);need(window.revision>0,"revision");p.u32(window.revision);
    p.point(window.origin);p.point(window.spawn);
    p.u32(window.plans.length);let total=0;
    for(const plan of window.plans){
        p.record(plan,8*1024*1024);
        need(Array.isArray(plan.colliders),"complete collider list required");
        total+=plan.colliders.length;need(total<=65536,"aggregate collider cap");
        p.u32(plan.colliders.length);for(const c of plan.colliders)p.record(c,4096);
    }
    p.u32(window.tiles.length);
    for(const t of window.tiles){need(t.chunk.length===2,"chunk");t.chunk.forEach(x=>p.i64(x));p.record(t,1057);}
    return p.finish();
}
export async function openDevelopmentAdmission(source) {
    const {instance}=await WebAssembly.instantiate(source,{});
    const w=instance.exports;
    return Object.freeze({project(raw){
        need(raw instanceof Uint8Array&&raw.length>0&&raw.length<=MAX,"raw request limit");
        const ptr=w.a07_admission_reserve(raw.length)>>>0;
        need(ptr&&ptr+raw.length<=w.memory.buffer.byteLength,"admission allocation");
        new Uint8Array(w.memory.buffer,ptr,raw.length).set(raw);
        need(w.a07_admission_project()===0,"A01 DEV/source admission rejected");
        const n=w.a07_admission_output_len(),out=w.a07_admission_output_ptr()>>>0;
        need(n>0&&n<=MAX&&out+n<=w.memory.buffer.byteLength,"admission output");
        return new Uint8Array(w.memory.buffer,out,n).slice();
    }});
}
export async function openDevelopmentPhysics({admissionWasm,physicsWasm,...identity}) {
    // Descriptor and independent expected identities pinned for lifetime.
    const fixed={...identity,context:identity.context.slice()};
    need(fixed.canonicalWorld===false,"development only");
    const admission=await openDevelopmentAdmission(admissionWasm);
    const physics=await createScenePhysics(physicsWasm);
    let loaded=false;
    const project=(window,catalog)=>admission.project(packDevelopmentRequest(fixed,window,catalog));
    return Object.freeze({
        canonicalWorld:false,contextId:fixed.contextId,sourceWorld:fixed.sourceWorld,
        loadDistrict(window,catalog){
            need(!loaded,"development session already initialized");
            const state=physics.loadDevelopmentProjection(project(window,catalog));loaded=true;return state;
        },
        prepareDistrict(window,catalog){
            need(loaded,"development session not initialized");
            return physics.prepareDevelopmentProjection(project(window,catalog));
        },
        validateDistrict:physics.validateDistrict,commitDistrict:physics.commitDistrict,
        abortDistrict:physics.abortDistrict,streamStatus:physics.streamStatus,
        snapshot:physics.snapshot,advance:physics.advance,events:physics.events
    });
}
