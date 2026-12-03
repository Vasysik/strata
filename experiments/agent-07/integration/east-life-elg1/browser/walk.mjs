import {inputState} from './s1-input.mjs';
import {sha,scene} from './scene.mjs';
import {renderer} from './gpu.mjs';
const $=s=>document.querySelector(s),step=1/60,canvas=$('canvas'),status=$('#status'),err=$('#error');
const name=new URLSearchParams(location.search).get('policy'), menu=$('#policy');if(['continue','freeze-annex','retire'].includes(name))menu.value=name;
$('form').addEventListener('submit',e=>{e.preventDefault();location.search='?policy='+encodeURIComponent(menu.value);});
async function start(policy){
 const get=async path=>{const r=await fetch(path,{cache:'no-store'});if(!r.ok)throw Error('Missing '+path);return new Uint8Array(await r.arrayBuffer());};
 const [bytes,wasm]=await Promise.all([get(policy+'.elp'),get('live.wasm')]);const s=await scene(bytes,policy);
 const {instance}=await WebAssembly.instantiate(wasm,{}),a=instance.exports,ptr=a.elg_live_reserve(bytes.length);if(!ptr)throw Error('A07 capacity');
 new Uint8Array(a.memory.buffer,ptr,bytes.length).set(bytes);if(a.elg_live_enter()!==0)throw Error('A07 refused ELP1');
 const model=s.model,gl=await renderer(canvas,s),keys=inputState();keys.enable();keys.orient(-Math.PI/2,0);
 const body=()=>Array.from({length:10},(_,i)=>a.elg_live_read(i)),initial=body().slice(0,3);
 let frames=0,stopped=0,travel=0,acc=0,last=null,released=true,fatal=false,maxXzStep=0,maxYStep=0,frameInput=null;
 const pressed=new Set();
 const codes=new Set(['KeyW','KeyA','KeyS','KeyD','Space','KeyC','ShiftLeft','ShiftRight','KeyE','KeyQ']);
 window.addEventListener('keydown',e=>{if(document.activeElement!==canvas||!codes.has(e.code))return;e.preventDefault();pressed.add(e.code);keys.down(e.code);});
 window.addEventListener('keyup',e=>{pressed.delete(e.code);keys.up(e.code);});
 function clear(){pressed.clear();keys.clear();keys.enable();acc=0;last=null;released=true;}
 window.addEventListener('blur',clear);document.addEventListener('visibilitychange',clear);canvas.addEventListener('blur',clear);
 canvas.addEventListener('pointerdown',e=>{canvas.focus();canvas.setPointerCapture(e.pointerId);released=false;});
 canvas.addEventListener('pointermove',e=>{if(!released)keys.look(e.movementX,e.movementY);});
 canvas.addEventListener('pointerup',()=>{released=true});canvas.addEventListener('pointercancel',()=>{released=true});
 function frame(t){if(fatal)return;
  try {const delta=last===null?0:Math.min(.16,Math.max(0,(t-last)/1000));last=t;acc+=delta;
   // Fixed simulation. A held key is sampled each tick; there are no canned route samples.
   let pose=body();while(acc>=step){const sample=keys.sample(16666667);frameInput=sample;
    const prev=pose;const result=a.elg_live_tick(sample.x,sample.z,sample.climb,sample.flags);if(result)throw Error(result===4?'Граница проверенной местности. Начни маршрут с улицы.':'A07 stopped: '+result);
    pose=body();const dxz=Math.hypot(pose[0]-prev[0],pose[2]-prev[2]),dy=Math.abs(pose[1]-prev[1]);travel+=dxz;
    maxXzStep=Math.max(maxXzStep,dxz);maxYStep=Math.max(maxYStep,dy);stopped=(Math.hypot(sample.x,sample.z)>.1&&dxz<.00001&&dy<.00001)?stopped+1:0;acc-=step;}
   const view=frameInput??{yaw:-Math.PI/2,pitch:0};
   gl.draw(pose.slice(3,6),view.yaw,view.pitch);frames++;if(frames===1)canvas.focus();
   if(frames===1||frames%20===0)status.textContent=menu.selectedOptions[0].text+' · от улицы '+travel.toFixed(1)+' м';
   requestAnimationFrame(frame);
  }catch(e){fatal=true;err.textContent=String(e);keys.clear();}}
 if(new URLSearchParams(location.search).has('inspect'))Object.defineProperty(window,'ELG1_OBSERVE',{value:(readCoverage=false)=>({world:model.parcel,policy,hash:s.hash,feet:body().slice(0,3),initial,tick:body()[6],recoveries:body()[7],grounded:body()[8],material:body()[9],stopped,travel,maxXzStep,maxYStep,held:[...pressed],frames,bodyCount:s.bodyCount,bodyTriangles:s.bodyTriangles,view:frameInput?{yaw:frameInput.yaw,pitch:frameInput.pitch}:null,gpu:gl.audit(readCoverage===true)})});
 requestAnimationFrame(frame);
}
if(name)start(name).catch(e=>{err.textContent=String(e);status.textContent='Не загружено';});

