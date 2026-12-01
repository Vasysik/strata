/* E1 review codec: exact A08/A09 revision 7b39438. No production activation. */
"use strict";
(function(root){
  const MAX={8:101,9:4167,10:2086,11:50566,12:2286};
  const ZERO="0".repeat(64), HEX=/^[0-9a-f]+$/;
  const fail=m=>{throw Error("E1: "+m);};
  const check=(v,m)=>{if(!v)fail(m);};
  const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
  const raw=(s,n)=>{check(typeof s==="string"&&s.length===n*2&&HEX.test(s),"hex");return Uint8Array.from(s.match(/../g),v=>parseInt(v,16));};
  const join=(...xs)=>{const a=new Uint8Array(xs.reduce((n,x)=>n+x.length,0));let at=0;for(const x of xs){a.set(x,at);at+=x.length;}return a;};
  const sameEntry=(a,b)=>a.id===b.id&&a.digest===b.digest;
  const scopeEq=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  function ordered(entries,lo,hi){
    check(Array.isArray(entries)&&entries.length>=lo&&entries.length<=hi,"count");
    let last="";
    for(const e of entries){raw(e.id,32);raw(e.digest,32);check(e.id>last&&e.id!==ZERO&&e.digest!==ZERO,"ordered unique IDs");last=e.id;}
  }
  function sizeAllowed(kind,n){
    return Number.isInteger(n)&&n<=MAX[kind]&&n>=({8:101,9:71,10:102,11:105,12:209}[kind]||Infinity);
  }
  class Reader{
    constructor(b){this.b=b;this.at=0;this.d=new DataView(b.buffer,b.byteOffset,b.byteLength);}
    take(n){check(Number.isInteger(n)&&n>=0&&this.at+n<=this.b.length,"truncated");const v=this.b.slice(this.at,this.at+n);this.at+=n;return v;}
    num(n,method){check(this.at+n<=this.b.length,"truncated");const v=this.d[method](this.at,true);this.at+=n;return v;}
    u8(){return this.num(1,"getUint8");} u16(){return this.num(2,"getUint16");}
    u32(){return this.num(4,"getUint32");} u64(){return this.num(8,"getBigUint64");}
    i64(){return this.num(8,"getBigInt64");} id(n=32){return hex(this.take(n));}
    done(){check(this.at===this.b.length,"trailing bytes");}
  }
  class Writer{
    constructor(n){this.b=new Uint8Array(n);this.d=new DataView(this.b.buffer);this.at=0;}
    put(v){this.b.set(v,this.at);this.at+=v.length;}
    num(n,method,v){this.d[method](this.at,v,true);this.at+=n;}
    u8(v){check(Number.isInteger(v)&&v>=0&&v<=255,"u8");this.num(1,"setUint8",v);}
    u16(v){check(Number.isInteger(v)&&v>=0&&v<=65535,"u16");this.num(2,"setUint16",v);}
    u32(v){check(Number.isInteger(v)&&v>=0&&v<=0xffffffff,"u32");this.num(4,"setUint32",v);}
    u64(v){check(typeof v==="bigint"&&v>=0n&&v<=0xffffffffffffffffn,"u64");this.num(8,"setBigUint64",v);}
    i64(v){check(typeof v==="bigint"&&v>=-(1n<<63n)&&v<(1n<<63n),"i64");this.num(8,"setBigInt64",v);}
    id(v,n=32){this.put(raw(v,n));}
    done(){check(this.at===this.b.length,"writer length");return this.b;}
  }
  function decode(kind,b){
    check(b instanceof Uint8Array&&sizeAllowed(kind,b.length),"length");
    const q=new Reader(b),m={kind,region:[q.i64(),q.i64()],round:q.id(16),request:q.u32()};
    check(m.round!=="0".repeat(32),"zero round");
    const entry=()=>({id:q.id(),digest:q.id()});
    const entries=(n,lo,hi,read)=>{check(n>=lo&&n<=hi,"count");const a=Array.from({length:n},read);ordered(a,lo,hi);return a;};
    if(kind===8){
      const present=q.u8(),cursor=q.id(),expected=q.id();
      check(present<=1&&(present?cursor!==ZERO&&expected!==ZERO:cursor===ZERO&&expected===ZERO),"cursor");
      m.cursor=present?cursor:null;m.expected=present?expected:null;
    }else if(kind===9){
      m.snapshot=q.id();m.flags=q.u8();
      check(m.snapshot!==ZERO&&!(m.flags&~7),"snapshot/flags");
      m.entries=entries(q.u16(),0,64,entry);
      check(!(m.flags&1)||m.entries.length>0,"empty more");
      check(!(m.flags&2)||(!(m.flags&1)&&m.entries.length===0),"restart page");
    }else if(kind===10){
      m.entries=entries(q.u16(),1,32,entry);
    }else if(kind===11){
      m.entries=entries(q.u16(),1,32,()=>{const e=entry();e.result=q.u8();const n=q.u16();check(e.result<=2&&(e.result===0?n>=232&&n<=1512:n===0),"batch item");e.frame=q.take(n);return e;});
    }else if(kind===12){
      m.operator=q.id();m.counter=q.u64();
      check(m.operator!==ZERO,"operator");
      m.entries=entries(q.u16(),1,32,()=>{const e=entry();e.persistence=q.u8();e.view=q.u8();e.reason=q.u8();check(e.persistence<=3&&e.view<=4&&e.reason<=7&&(e.persistence===1?e.view!==0:e.view===0),"receipt status");return e;});
      m.signature=q.take(64);
    }else fail("kind");
    q.done();return m;
  }
  function encode(m){
    const k=m.kind;let n;
    if(k===8)n=101;
    else if(k===9){ordered(m.entries,0,64);n=71+64*m.entries.length;}
    else if(k===10){ordered(m.entries,1,32);n=38+64*m.entries.length;}
    else if(k===11){ordered(m.entries,1,32);for(const e of m.entries)check(e.frame instanceof Uint8Array&&e.frame.length<=1512,"frame length");n=38+m.entries.reduce((v,e)=>v+67+e.frame.length,0);}
    else if(k===12){ordered(m.entries,1,32);n=142+67*m.entries.length;}
    else fail("kind");
    check(sizeAllowed(k,n)&&Array.isArray(m.region)&&m.region.length===2,"shape");
    const w=new Writer(n);w.i64(m.region[0]);w.i64(m.region[1]);w.id(m.round,16);w.u32(m.request);
    const entry=e=>{w.id(e.id);w.id(e.digest);};
    if(k===8){w.u8(m.cursor==null?0:1);w.id(m.cursor??ZERO);w.id(m.expected??ZERO);}
    else if(k===9){w.id(m.snapshot);w.u8(m.flags);w.u16(m.entries.length);m.entries.forEach(entry);}
    else if(k===10){w.u16(m.entries.length);m.entries.forEach(entry);}
    else if(k===11){w.u16(m.entries.length);for(const e of m.entries){entry(e);w.u8(e.result);w.u16(e.frame.length);w.put(e.frame);}}
    else{w.id(m.operator);w.u64(m.counter);w.u16(m.entries.length);for(const e of m.entries){entry(e);w.u8(e.persistence);w.u8(e.view);w.u8(e.reason);}check(m.signature instanceof Uint8Array&&m.signature.length===64,"signature length");w.put(m.signature);}
    const b=w.done();decode(k,b);return b;
  }
  function receiptPreimage(world,recipient,recipientNonce,issuerNonce,payload){
    decode(12,payload);
    return join(new TextEncoder().encode("STRATA/receipt/C1\0"),raw(world,32),raw(recipient,32),raw(recipientNonce,16),raw(issuerNonce,16),payload.subarray(0,payload.length-64));
  }
  async function verifyReceipt(payload,context){
    const m=decode(12,payload);
    check(m.operator===context.issuer&&context.operatorGroups instanceof Map&&typeof context.operatorGroups.get(m.operator)==="string"&&context.operatorGroups.get(m.operator).length>0,"unpinned operator");
    check(m.round===context.round&&m.request===context.request&&scopeEq(m.region,context.region)&&m.counter>context.lastCounter,"receipt replay/context");
    check(m.entries.length===context.entries.length&&m.entries.every((e,i)=>sameEntry(e,context.entries[i])),"receipt entries");
    const key=await crypto.subtle.importKey("raw",raw(m.operator,32),"Ed25519",false,["verify"]);
    check(await crypto.subtle.verify("Ed25519",key,m.signature,receiptPreimage(context.world,context.recipient,context.recipientNonce,context.issuerNonce,payload)),"receipt signature");
    return {...m,group:context.operatorGroups.get(m.operator)};
  }
  async function signReceipt(m,context,privateKey){
    check(m.operator===context.issuer,"issuer");
    const unsigned=encode({...m,signature:new Uint8Array(64)});
    const signature=new Uint8Array(await crypto.subtle.sign("Ed25519",privateKey,receiptPreimage(context.world,context.recipient,context.recipientNonce,context.issuerNonce,unsigned)));
    return encode({...m,signature});
  }
  // One authenticated ordered channel; no implicit persistent state or trust.
  // Tracks both directions, including completed round nonces (bounded; reconnect on cap).
  class Ledger{
    constructor(scopeValid,now=()=>performance.now()){
      this.scopeValid=scopeValid;this.now=now;this.rounds=new Map();this.used=new Set();this.regions=new Set();this.counter=-1n;this.busy=false;this.batches=[];
    }
    start(m,direction){
      check(m.kind===8&&m.request===0&&m.cursor===null&&m.expected===null&&this.scopeValid(m.region),"round start");
      check(this.rounds.size<2&&this.used.size<128&&!this.used.has(m.round),"round cap/reuse");
      const region=m.region.join(",");check(this.regions.has(region)||this.regions.size<8,"region cap");
      this.regions.add(region);this.used.add(m.round);
      const state={region:m.region,dir:direction,number:0,expires:this.now()+30000,phase:"query",cursor:null,snapshot:null,offered:[],requested:[],found:[],more:false};
      this.rounds.set(m.round,state);return state;
    }
    get(m,dir){
      const s=this.rounds.get(m.round);
      check(s&&s.dir===dir&&s.expires>this.now()&&scopeEq(m.region,s.region),"unknown/expired round");
      return s;
    }
    next(s,m,phase){
      check(s.phase===phase&&s.number<0xffffffff&&m.request===s.number+1,"request sequence");
      s.number=m.request;
    }
    page(m,dir){
      const s=this.get(m,dir);check(s.phase==="query"&&m.request===s.number,"page context");
      if(m.flags&2){this.rounds.delete(m.round);return null;}
      check((s.snapshot===null||s.snapshot===m.snapshot)&&m.entries.every(e=>s.cursor===null||e.id>s.cursor),"page snapshot/cursor");
      s.snapshot=m.snapshot;s.offered=m.entries;s.more=Boolean(m.flags&1);s.phase="page";s.degraded=Boolean(m.flags&4);return s;
    }
    query(m,dir){
      if(!this.rounds.has(m.round))return this.start(m,dir);
      const s=this.get(m,dir);this.next(s,m,"page");
      check(s.more&&s.offered.length&&m.cursor===s.offered.at(-1).id&&m.expected===s.snapshot,"continuation");
      s.cursor=m.cursor;s.phase="query";return s;
    }
    request(m,dir){
      const s=this.get(m,dir);this.next(s,m,"page");
      check(m.entries.every(e=>s.offered.some(x=>sameEntry(x,e))),"unadvertised request");
      s.requested=m.entries;s.phase="request";return s;
    }
    batch(m,dir){
      const s=this.get(m,dir);check(s.phase==="request"&&m.request===s.number&&m.entries.length===s.requested.length&&m.entries.every((e,i)=>sameEntry(e,s.requested[i])),"batch context");
      const now=this.now();this.batches=this.batches.filter(t=>now-t<1000);check(this.batches.length<2,"batch rate");this.batches.push(now);
      s.found=m.entries.filter(e=>e.result===0);s.phase="batch";return s;
    }
    receipt(m,dir){
      const s=this.get(m,dir);check(s.phase==="batch"&&m.request===s.number,"receipt context");
      // Receipts describe exact requested entries, including unavailable results.
      check(m.entries.length===s.requested.length&&m.entries.every((e,i)=>sameEntry(e,s.requested[i])),"receipt set");
      check(m.entries.every(e=>e.persistence!==1||s.found.some(x=>sameEntry(x,e))),"receipt for unavailable bytes");
      check(m.counter>this.counter,"receipt counter replay");
      this.counter=m.counter;s.phase="page";s.offered=s.offered.filter(e=>!s.requested.some(x=>sameEntry(x,e)));
      return s;
    }
    finish(round){this.rounds.delete(round);}
    expire(){for(const [id,s] of this.rounds)if(s.expires<=this.now())this.rounds.delete(id);}
  }
  const api=Object.freeze({MAX,encode,decode,sizeAllowed,receiptPreimage,verifyReceipt,signReceipt,Ledger});
  if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.StrataE1=api;
})(typeof globalThis!=="undefined"?globalThis:this);
