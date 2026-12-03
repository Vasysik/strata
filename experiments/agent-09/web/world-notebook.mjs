// A09 world-level browser notebook facade, C1 unchanged.
// Reuse the exact accepted EventCodec and IndexedOutbox; no new DB, signer,
// world generator, migration, transport, or claim of global author identity.
import {EventCodec, IndexedOutbox} from './outbox.mjs';
const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join('');
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const I64_MIN=-(1n<<63n), I64_MAX=(1n<<63n)-1n, REGION=400000n;
const WASM_SHA='3d9a6540f0800a42fa3b2215d875f7d570eb281ad9995a14a89d30199fb9ee84';
const OUTBOX_DB='strata-a09-c1';
const MAX_PAGE=64;
function i64(v){need(typeof v==='bigint'&&v>=I64_MIN&&v<=I64_MAX,'expected i64 BigInt');return v;}
function floorDiv(v){const q=v/REGION;return v%REGION<0n?q-1n:q;}
export function regionForPosition(position){
 need(Array.isArray(position)&&position.length===3,'expected global Vec3 cm');
 const [x,,z]=position.map(i64);return [floorDiv(x),floorDiv(z)];
}
function regionPair(region){
 need(Array.isArray(region)&&region.length===2,'expected RegionKey');
 return region.map(i64);
}
const digest=async b=>hex(new Uint8Array(await crypto.subtle.digest('SHA-256',b)));
function byteCopy(value,n,max){
 need(value instanceof Uint8Array&&(n===null||value.length===n)&&value.length<=max,'invalid bounded bytes');
 return value.slice();
}
function parseKey(key,prefix){
 need(typeof key==='string'&&key.startsWith(prefix),'invalid outbox key');
 const suffix=key.slice(prefix.length),parts=suffix.split(':');
 need(parts.length===2&&parts.every(p=>/^(0|-?[1-9][0-9]{0,18})$/.test(p)),'invalid scope key');
 const region=regionPair(parts.map(BigInt));
 need(region.join(':')===suffix,'noncanonical scope key');
 return region;
}

export class WorldNotebook{
 // The host MUST obtain manifest/generator/params from its independently
 // approved producer bundle. expectedWorld is the approved external WorldId.
 // No automatic selection of another world and no fixture fallback.
 static async open({manifest,generator,parameters,expectedWorld,initialPosition,
                    wasmUrl=new URL('./strata_a09_signed_log.wasm',import.meta.url)}){
  const m=byteCopy(manifest,160,160),g=byteCopy(generator,null,2*1024*1024),
        p=byteCopy(parameters,null,2*1024*1024);
  need(/^[0-9a-f]{64}$/.test(expectedWorld),'expected approved WorldId');
  need(await digest(g)===hex(m.subarray(64,96))&&await digest(p)===hex(m.subarray(96,128)),
       'manifest commitments mismatch');
  const response=await fetch(wasmUrl);need(response.ok,'A09 WASM unavailable');
  const wasm=new Uint8Array(await response.arrayBuffer());
  need(wasm.length===179708&&await digest(wasm)===WASM_SHA,'A09 artifact mismatch');
  const {instance}=await WebAssembly.instantiate(wasm,{});
  const codec=new EventCodec(instance,m,regionForPosition(initialPosition));
  need(hex(codec.world)===expectedWorld,'A09 WorldId mismatch');
  const box=await IndexedOutbox.open(codec,OUTBOX_DB);
  return new WorldNotebook(instance,m,expectedWorld,box);
 }
 constructor(instance,manifest,world,box){
  this.instance=instance;this.manifest=manifest;this.world=world;this.box=box;
  this.closed=false;
 }
 requireOpen(){need(!this.closed,'notebook closed');}
 // New region facade only, same single IDB database/connection and WASM.
 // The accepted codec resets its synchronous scope on each operation.
 scope(region){
  this.requireOpen();
  const codec=new EventCodec(this.instance,this.manifest,regionPair(region));
  need(hex(codec.world)===this.world,'world mismatch');
  return new IndexedOutbox(codec,this.box.db);
 }
 // A10 owns physical visit/discovery authorization. This method checks
 // canonical coordinates/signatures, not proof of actual player locomotion.
 async append(position,text,kind=1){
  const pos=position.slice(),box=this.scope(regionForPosition(pos));
  return this.project(box,await box.appendNote(pos,text,kind));
 }
 project(box,entry){
  const m=box.codec.verify(entry.frame);
  need(entry.id===hex(m.id)&&entry.state==='pending'&&entry.replicated===0,'unexpected local state');
  return {...entry,author:hex(m.author),counter:String(m.counter),prev:hex(m.prev),
          object:hex(m.object),kind:m.kind,op:m.op,region:box.codec.region.map(String)};
 }
 async readRegion(region){
  const box=this.scope(region);
  return (await box.pending()).map(entry=>this.project(box,entry));
 }
 // Bounded metadata page only, no unbounded getAll of seeds/frames.
 // Cursor is a canonical full IDB scope key. IndexedDB lexicographic order
 // is deliberately opaque; no promises of geographic sort or snapshot isolation.
 async regions(after=null,limit=32){
  this.requireOpen();
  need(Number.isInteger(limit)&&limit>=1&&limit<=MAX_PAGE,'region page limit');
  const prefix=this.world+':';
  if(after!==null){const r=parseKey(after,prefix);this.scope(r);}
  const range=IDBKeyRange.bound(after??prefix,prefix+'\uffff',after!==null,false);
  const keys=await new Promise((ok,no)=>{
   const tx=this.box.db.transaction('outbox','readonly');
   const request=tx.objectStore('outbox').getAllKeys(range,limit+1);
   tx.oncomplete=()=>ok(request.result);
   tx.onabort=()=>no(tx.error||Error('scope catalogue aborted'));
  });
  const result=keys.slice(0,limit).map(key=>{
   const r=parseKey(key,prefix);this.scope(r);
   return {key,region:r.map(String)};
  });
  return {regions:result,next:keys.length>limit?result.at(-1).key:null};
 }
 close(){if(!this.closed){this.closed=true;this.box.close();}}
}
