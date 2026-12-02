// Playwright-only observer. Never calls game advance, renderer audit or a GPU fence.
(()=>{
const clock=()=>performance.now(),raf=requestAnimationFrame.bind(window);
const frames=[],resources=[],tasks=[],webgl=[],keys=[],windows=[],phases=[],observed=[],spans=[];
let previous=null, phase="boot", sample=0, pending=null, lastState=null, lastPoll=-1;
const meta={timeOrigin:performance.timeOrigin,visibility:[],cpuWebGlCalls:true,
  longTaskSupported:PerformanceObserver.supportedEntryTypes.includes("longtask")};
try{performance.setResourceTimingBufferSize(2048);}catch{}
function qa(){try{return window.STRATA_S1_QA?.()??null;}catch{return null;}}
function stream(){try{return window.STRATA_S1_STREAM?.()??null;}catch{return null;}}
function mark(name){phase=name;phases.push({name,at:clock()});}
function begin(name,detail={}){return {name,detail,phase,start:clock()};}
function end(span){const finish=clock();spans.push({...span,end:finish,duration:finish-span.start});}
function time(name,fn,detail={}){const span=begin(name,detail);try{return fn();}finally{end(span);}}
async function wait(name,fn,detail={}){const span=begin(name,detail);try{return await fn();}finally{end(span);}}
window.__AGC3_PERF_PROBE=Object.freeze({mark,begin,end,time,wait,
  read:()=>({meta,frames,resources,tasks,webgl,keys,windows,phases,observed,spans})});
document.addEventListener('visibilitychange',()=>meta.visibility.push({at:clock(),value:document.visibilityState}));
window.addEventListener('keydown',ev=>{
 if(ev.code!=='KeyW'||ev.repeat||!ev.isTrusted)return;
 const q=qa();
 if(!q?.playing || !q.feet)return;
 pending={at:clock(),eventTimeStamp:ev.timeStamp,startFeet:q.feet.slice(),startTick:q.tick,phase};
},true);
window.addEventListener('keyup',ev=>{
 if(ev.code==='KeyW'&&pending){keys.push({...pending,censoredAt:clock(),reason:'released before motion observed'});pending=null;}
},true);
try {
 const po=new PerformanceObserver(list=>{
  for(const r of list.getEntries())resources.push({name:r.name,start:r.startTime,
   request:r.requestStart,responseStart:r.responseStart,responseEnd:r.responseEnd,
   transferSize:r.transferSize,encodedBodySize:r.encodedBodySize});
 });
 po.observe({type:'resource',buffered:true});
}catch{}
if(meta.longTaskSupported)try {
 const po=new PerformanceObserver(list=>{for(const r of list.getEntries())tasks.push({start:r.startTime,duration:r.duration});});
 po.observe({type:'longtask',buffered:true});
}catch{}
for(const T of [window.WebGLRenderingContext,window.WebGL2RenderingContext]){
 if(!T)continue;
 for(const name of ['bufferData','bufferSubData','getBufferSubData','readPixels']){
  const descriptor=Object.getOwnPropertyDescriptor(T.prototype,name);
  if(!descriptor?.value)continue;
  const original=descriptor.value;
  Object.defineProperty(T.prototype,name,{...descriptor,value:function(...args){
    const start=clock();
    try{return Reflect.apply(original,this,args);}
    finally{const duration=clock()-start;if(duration>=.3&&webgl.length<20000)webgl.push({name,start,duration,phase});}
  }});
 }
}
function tick(t){
 raf(tick);
 const stamp=clock();
 if(previous!==null&&frames.length<60000)frames.push({start:previous,end:t,delta:t-previous,observedAt:stamp,phase,
   active:document.visibilityState==='visible'});
 previous=t;
 if(pending || (++sample%6===0)){
  const q=qa();
  if(q?.playing && q.feet){
   if(pending&&q.tick>pending.startTick&&Math.hypot(q.feet[0]-pending.startFeet[0],q.feet[2]-pending.startFeet[2])>=1){
    keys.push({...pending,observedAt:stamp,delayMs:stamp-pending.at,observedFeet:q.feet,observedTick:q.tick});pending=null;
   }
   if(observed.length<10000)observed.push({at:stamp,tick:q.tick,frames:q.engine?.frames,feet:q.feet,
           worldWindow:q.engine?.windowWest,blocked:q.engine?.blocked,phase});
   if(stamp-lastPoll>=125){
    lastPoll=stamp;
    const s=stream();
    if(s){const {windowWest,requested,prepared,revision,source,transfers}=s;
      const k=JSON.stringify([windowWest,requested,prepared,revision,source?.loads,source?.working]);
      if(k!==lastState){lastState=k;windows.push({at:stamp,windowWest,requested,prepared,revision,source,
        transferCount:transfers?.length});}
    }
   }
  }
 }
}
raf(tick);
})();
