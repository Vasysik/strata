// Existing A09 facade, exact signature/IDB implementation; A10 only authorizes visits.
import {WorldNotebook} from './storage/world-notebook.mjs';
const need=(v,m)=>{if(!v)throw Error(m);};
const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join('');
function display(e){
 need(e.kind===1&&e.op===1&&e.state==='pending'&&e.replicated===0,'Unexpected verified A09 record');
 const frame=e.frame,d=new DataView(frame.buffer,frame.byteOffset,frame.byteLength);
 const feet=[168,176,184].map(i=>Number(d.getBigInt64(i,true))),n=d.getUint16(192,true);
 need(d.getUint16(162,true)===0&&d.getUint32(164,true)+232===frame.length&&feet.every(Number.isSafeInteger)&&n>0&&n<=998&&194+n+64===frame.length,'A09 note projection');
 return {id:e.id,author:e.author,counter:e.counter,prev:e.prev,feet,text:new TextDecoder('utf-8',{fatal:true}).decode(frame.subarray(194,194+n)),frameHex:hex(frame),status:'signed-local-pending',replicated:0};
}
export async function openWorldNotes({manifest,generator,parameters,physics,initialPosition,roomValidator}){
 const notebook=await WorldNotebook.open({manifest,generator,parameters,expectedWorld:physics.worldId,initialPosition});
 const bounds=roomValidator?[]:physics.plan.rooms.map(r=>({min:r.min.map((v,i)=>v+physics.origin[i]),max:r.max.map((v,i)=>v+physics.origin[i])}));
 const valid=feet=>feet.length===3&&feet.every(Number.isSafeInteger)&&(roomValidator?roomValidator(feet):bounds.filter(b=>feet.every((v,i)=>v>=b.min[i]&&v<b.max[i])).length===1);
 return {async pending(){
  const result=[];let cursor=null,pages=0;
  do{const page=await notebook.regions(cursor,32);for(const r of page.regions){for(const e of await notebook.readRegion(r.region.map(BigInt)))if(e.kind===1&&e.op===1){const n=display(e);if(valid(n.feet))result.push(n);need(result.length<=4096,'Notebook display budget');}}cursor=page.next;need(++pages<=128,'Notebook region budget');}while(cursor!==null);
  return result;
 },async append(feet,text){need(valid(feet),'Note requires unambiguous canonical room');return display(await notebook.append(feet.map(BigInt),text,1));},close(){notebook.close();}};
}
