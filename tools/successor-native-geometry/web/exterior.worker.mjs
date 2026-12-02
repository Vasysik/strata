// Dedicated worker for the exact source-only exterior slice; never an engine admission.
const FIXTURE_SHA = 'b27621a8729150c10158592d38538053a080cb30a032194da7fab1f56cec7818';
const PARCELS = [
  'c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9',
  '2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb'
];
const hex=b=>Array.from(new Uint8Array(b), x=>x.toString(16).padStart(2,'0')).join('');
const digest=async b=>hex(await crypto.subtle.digest('SHA-256',b));

async function readLocal(name, cap) {
  const current=new URL(self.location.href),url=new URL(name,current);
  if(!['http:','https:'].includes(current.protocol)||url.origin!==current.origin)
    throw Error('Exterior worker requires same-origin HTTP(S) source');
  const r=await fetch(url,{cache:'no-store',redirect:'error'});
  if(!r.ok||!r.body)throw Error('Missing exact exterior worker input: '+name);
  const reader=r.body.getReader(),b=new Uint8Array(cap);
  let used=0;
  try{
    for(;;){
      const data=await reader.read();
      if(data.done)break;
      if(used+data.value.length>cap)throw Error('Exterior worker input exceeds its exact budget');
      b.set(data.value,used);used+=data.value.length;
    }
  }finally{
    try{await reader.cancel();}finally{reader.releaseLock();}
  }
  if(used===0)throw Error('Empty worker input');
  return b.slice(0,used);
}
let loading=null;
function load() {
  return loading ??= (async()=>{
    const [source,wasm]=await Promise.all([
      readLocal('source.json',80_000),
      readLocal('strata_dev_exterior_worker.wasm',4*1024*1024)
    ]);
    if(await digest(source)!==FIXTURE_SHA)throw Error('Exact source digest mismatch');
    const {instance}=await WebAssembly.instantiate(wasm,{});
    const e=instance.exports;
    if(!(e.memory instanceof WebAssembly.Memory)||
       ['reserve','generate','output_ptr','output_size'].some(name=>typeof e['exterior_'+name]!=='function'))
      throw Error('Unsupported exterior worker WASM ABI');
    return {source,e};
  })();
}

function readOutput(e) {
  const ptr=e.exterior_output_ptr(),size=e.exterior_output_size();
  if(ptr===0||size===0||size>256*1024||ptr+size>e.memory.buffer.byteLength)throw Error('Invalid generator output');
  return new Uint8Array(e.memory.buffer,ptr,size).slice();
}

self.onmessage=async ({data})=>{
  const request=data?.request;
  try{
    const parcel=data?.parcel, which=PARCELS.indexOf(parcel);
    if(!Number.isSafeInteger(request)||request<0||which<0)throw Error('Unsupported exact parcel request');
    const {source,e}=await load();
    const ptr=e.exterior_reserve(source.byteLength);
    if(ptr===0||ptr+source.byteLength>e.memory.buffer.byteLength)throw Error('Invalid generator input reservation');
    new Uint8Array(e.memory.buffer,ptr,source.byteLength).set(source);
    const status=e.exterior_generate(which), bytes=readOutput(e);
    if(status!==0)throw Error(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
    // All synchronous WASM calls finish before the next event can touch shared module memory.
    self.postMessage({request,parcel,ok:true,visualOnly:true,bytes:bytes.buffer},[bytes.buffer]);
  }catch(e){
    self.postMessage({request,ok:false,error:String(e.message??e)});
  }
};
