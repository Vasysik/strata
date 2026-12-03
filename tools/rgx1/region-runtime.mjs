import {makeView,C} from './region-render.mjs';
const need=(v,m)=>{if(!v)throw Error(m)};
const hash=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('');
const same=(a,b)=>a.length===b.length&&a.every((v,i)=>Object.is(v,b[i]));
export async function openRegion({canvas}){
 const worker=new Worker(new URL('./region-worker.mjs',import.meta.url),{type:'module'});let pending=null,seq=0;const loads=[];
 worker.onmessage=({data})=>{if(pending?.id!==data.id)return;const p=pending;pending=null;clearTimeout(p.timer);if(data.error)p.no(Error(data.error));else p.ok(data)};
 worker.onerror=(e)=>{if(pending){clearTimeout(pending.timer);pending.no(Error(e.message));pending=null}};
 const ask=(k,tick)=>new Promise((ok,no)=>{need(!pending,'Pending region');loads.push({k,tick});const id=++seq,timer=setTimeout(()=>{if(pending?.id===id){pending=null;no(Error('Region worker timeout'))}},30000);pending={id,timer,ok,no};worker.postMessage({id,k})});
 const [render,bin,home]=await Promise.all([makeView(canvas),fetch(new URL('./controller.wasm',import.meta.url)).then(r=>r.arrayBuffer()),ask('home',0)]);
 need(await hash(bin)==='136536872b2837631870014817c0abc1670604c93fd66897cd34b93d50c29360','Regional physics ABI hash');
 const e=(await WebAssembly.instantiate(bin,{})).instance.exports;const copy=buf=>{const ptr=e.rgw_buffer(buf.length);need(ptr>0,'Physics buffer');new Uint8Array(e.memory.buffer,ptr,buf.length).set(buf);};
 const get=()=>Array.from({length:8},(_,i)=>e.rgw_sample(i));const getEye=()=>[e.rgx_eye(0),e.rgx_eye(1),e.rgx_eye(2)];
 const west=await render.stage(home.page);copy(home.packet);need(e.rgw_open()===0,'Home physics rejected');render.commit(west);
 const meta={contextId:C,sourceWorld:C,canonicalWorld:false,manifestVerified:true,stage:'dev-regional-ground'};
 let yawNow=-1.05;let state=get(),paused=true,phase='home',failure='',wall=0,remainder=0,dist=0,cross=0,maxDy=0,minY=state[1],maxY=state[1],draw=0;const swaps=[];
 function changed(old,kind){const n=get();need(same(old.slice(0,7),n.slice(0,7)),'Changed actor during region transaction');swaps.push({kind,tick:n[3],feet:n.slice(0,3),from:old[7],to:n[7]});state=n;}
 async function next(){
  if(phase!=='home')return;phase='loading';
  let item=null;
  try{const response=await ask('neighbor',state[3]);item=await render.stage(response.page);
   // No await/frame/tick between physics and visible resident publication.
   copy(response.packet);const old=get();need(e.rgx_attach()===0,'Full pair admission failed');
   render.commit(item);item=null;changed(old,'GPU+physics');phase='ready';
  }catch(err){if(item)render.drop(item);failure=String(err);phase='failed'}
 }
 const sample=()=>({world:C,tick:state[3],feet:[1600000+Math.round(state[0]*100),Math.round(state[1]*100),1690000+Math.round(state[2]*100)],
  room:null,planHash:null,grounded:state[5]===1,material:state[6],crossings:[],acoustic:{wind:.5,rain:0,hum:0,pan:0}});
 function tick(x,z){const old=state;
  if(phase==='home'&&old[0]>-280)void next();
  if(phase==='ready'){
   const k=old[7];let n=k;if(k===1&&old[0]>100&&x>0)n=2;
   else if(k===2&&old[0]<80&&x<0)n=1;else if(k===1&&old[0]<-100&&x<0)n=0;
   else if(k===0&&old[0]>-80&&x>0)n=1;
   if(k!==n){need(e.rgw_switch(n)===0,'Invalid footprint switch');changed(old,'support');}
  }
  const code=e.rgw_walk(x,z);
  if(code===7){need(same(get(),state),'Region boundary moved player');wall++;return}
  need(code===0,'A07 walk '+code);state=get();
  need(state[4]===0&&state[5]===1&&state[6]===1&&state[3]===old[3]+1,'Lost A07 support');
  if((state[0]<0)!==(old[0]<0))cross++;
  dist+=Math.hypot(state[0]-old[0],state[2]-old[2]);maxDy=Math.max(maxDy,Math.abs(state[1]-old[1]));minY=Math.min(minY,state[1]);maxY=Math.max(maxY,state[1]);
 }
 const api={metadata:()=>meta,initialView:()=>({yaw:-1.05,pitch:-.10}),pause(){paused=true;remainder=0},resume(){paused=false;remainder=0},
 setQuality:q=>render.quality(q),advance(s){if(failure)throw Error(failure);if(!paused){
 remainder+=s.ns*60;while(remainder>=1000000000){tick(s.x,s.z);remainder-=1000000000}
 }return sample()},draw({yaw,pitch}){yawNow=yaw;render.draw(getEye(),yaw,pitch);draw++},auditGpu:()=>render.audit(),evidence:()=>({phase,loads:loads.map(v=>({...v})),swaps:structuredClone(swaps),recoveries:state[4],grounded:!!state[5],stage:state[7],dist,cross,maxDy,heightRange:[minY,maxY],edgeRefusals:wall,draw,local:state.slice(0,3),failure}),
 regionCaption:()=>['С','СВ','В','ЮВ','Ю','ЮЗ','З','СЗ'][(Math.round(yawNow*4/Math.PI)+8)%8]+' · '+(phase==='failed'?'Ошибка проверки соседнего региона':phase==='loading'?'Вычисляется рельеф за гребнем…':state[0]>=0?'Восточный склон · сектор 4:4':'Западный склон · сектор 3:4'),
 };
 return api;
}
export const regionExplore={observe(){},history:()=>null,discovered:()=>[],canDiscover:()=>false,canNote:()=>false};

