(() => {
 const P=window.INDOOR={phase:'boot',frames:[],long:[],gpu:[],fetch:[],input:[],versions:[],lim:10000};
 let ops={}, prev={}, epoch=0, exports0=null, opBytes=0;
 const now=()=>performance.now(), rawRAF=window.requestAnimationFrame.bind(window);
 const keys=new Set();
 for(const type of ['keydown','keyup'])document.addEventListener(type,e=>{
  if(!['KeyW','KeyA','KeyS','KeyD','KeyE'].includes(e.code)||e.repeat)return;
  if(type==='keydown')keys.add(e.code);else keys.delete(e.code);
  P.input.push([now(),P.phase,type,e.code]);
 },true);
 const add=(name,ms,bytes=0)=>{
  const a=ops[name]??=( [0,0,0,0] );a[0]++;a[1]+=ms;a[2]=Math.max(a[2],ms);a[3]+=bytes;
 };
 const frames=new WeakMap();
 window.requestAnimationFrame=function(cb){
  let f=frames.get(cb);
  if(!f){
   const stack=new Error().stack||'', src=stack.includes('/render/renderer.js')?'renderer':stack.includes('/s1-app.mjs')?'app':null;
   if(!src)return rawRAF(cb);
   f=function(t){const s=now();try{return cb(t);}finally{add('RAF:'+src,now()-s);}};
   frames.set(cb,f);
  }
  return rawRAF(f);
 };
 for(const name of ['drawArrays','drawElements','readPixels','getBufferSubData','texImage2D','texSubImage2D','bufferData','bufferSubData','getError','getParameter','getUniformLocation','clientWaitSync','finish','getQueryParameter','flush']){
  const proto=WebGL2RenderingContext.prototype,original=proto[name];
  if(typeof original!=='function')continue;
  proto[name]=function(...args){
   const start=now();try{return original.apply(this,args);}
   finally{
    const dt=now()-start;
    add('GL:'+name,dt,name==='drawArrays'?args[2]:name==='drawElements'?args[1]:0);
    if(dt>4||['readPixels','getBufferSubData','texImage2D','texSubImage2D'].includes(name)){
     const wh=name==='readPixels'?[args[2],args[3]]:null;
     P.gpu.push([start,P.phase,name,dt,wh]);
    }
   }
  };
 }
 for(const method of ['instantiate','instantiateStreaming']){
  const original=WebAssembly[method]; if(!original)continue;
  WebAssembly[method]=async function(...args){
   const ret=await original.apply(this,args),e=ret.instance?.exports;
   if(!e?.a07_unified_read)return ret;
   exports0=e;const out={...e};
   for(const key of ['reserve','prepare','validate','commit','seal','advance','door_prepare','abort','rollback']){
    const n='a07_unified_'+key, orig=e[n];if(typeof orig!=='function')continue;
    out[n]=(...a)=>{const s=now();try{return orig(...a);}finally{add('WASM:'+key,now()-s);}};
   }
   return {...ret,instance:{exports:out}};
  };
 }
 const fetch0=window.fetch.bind(window);
 window.fetch=async function(resource,...args){
  const t=now(),phase=P.phase;let status;
  try{const r=await fetch0(resource,...args);status=r.status;return r;}
  finally{P.fetch.push([t,phase,String(resource?.url??resource),now()-t,status]);}
 };
 if(PerformanceObserver.supportedEntryTypes.includes('longtask')){
  new PerformanceObserver(l=>{for(const e of l.getEntries())P.long.push([e.startTime,e.duration,e.name]);}).observe({entryTypes:['longtask']});
 }
 let last=0,lastPhase=null;
 function read(){
  if(!exports0)return null;
  const r=exports0.a07_unified_read;
  return {pose:[r(0),r(1),r(2)],tick:r(5),body:r(8),recoveries:r(6),support:r(23),window:r(9),revision:r(4),historical:r(14),nonce:r(15),eligibility:r(21)};
 }
 P.read=read;
 function frame(t){
  const data=read(),canvas=document.querySelector('canvas');
  if(last&&lastPhase===P.phase&&P.frames.length<P.lim){
   const data2={start:last,gap:t-last,phase:P.phase,ops,data,keys:[...keys],size:canvas?[canvas.width,canvas.height]:null};
   P.frames.push(data2);
  }
  ops={};last=t;lastPhase=P.phase;rawRAF(frame);
 }
 rawRAF(frame);
})();
