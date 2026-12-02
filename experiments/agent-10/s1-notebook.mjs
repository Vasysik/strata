// A10 presentation of A09-verified STSE create payloads, not an event codec or signer.
import {EventCodec,IndexedOutbox} from './storage/outbox.mjs';
const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join('');
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
export function displayVerifiedNote(codec,entry){
 const frame=entry.frame,m=codec.verify(frame);
 need(m.kind===1&&m.op===1&&entry.id===hex(m.id)&&entry.state==='pending'&&entry.replicated===0,'Unexpected signed notebook record');
 // C1 section 4: a verified create has zero dependencies and position+UTF8 payload.
 const d=new DataView(frame.buffer,frame.byteOffset,frame.byteLength);
 need(d.getUint16(162,true)===0&&d.getUint32(164,true)+232===frame.length,'Unexpected verified create layout');
 const feet=[168,176,184].map(i=>Number(d.getBigInt64(i,true)));
 const len=d.getUint16(192,true);
 need(feet.every(Number.isSafeInteger)&&len>0&&len<=998&&194+len+64===frame.length,'Invalid verified note projection');
 return {id:entry.id,author:hex(m.author),counter:String(m.counter),prev:hex(m.prev),feet,
  text:new TextDecoder('utf-8',{fatal:true}).decode(frame.subarray(194,194+len)),
  frameHex:hex(frame),status:'signed-local-pending',replicated:0};
}
export async function openNotebook(manifest,world,physics,roomId){
 need(new TextDecoder().decode(manifest.subarray(16,32))==='STRATA-S1-DEV001','Official external S1 namespace required');
 const ids=Array.isArray(roomId)?roomId:[roomId];
 need(ids.length>0&&ids.length<=65536&&new Set(ids).size===ids.length,'Invalid notebook rooms');
 const selected=new Set(ids),rooms=physics.plan.rooms.filter(r=>selected.has(r.id));
 need(rooms.length===ids.length,'A05 canonical notebook room missing');
 const bounds=rooms.map(room=>({min:room.min.map((v,i)=>v+physics.origin[i]),max:room.max.map((v,i)=>v+physics.origin[i])}));
 const region=p=>[Math.floor(p[0]/400000),Math.floor(p[2]/400000)];
 const scopes=new Map(),keys=new Set();
 for(const {min,max} of bounds){
  const lo=region(min),hi=region(max.map(v=>v-1));need(lo.every(Number.isSafeInteger)&&hi.every(Number.isSafeInteger)&&hi[0]-lo[0]<=1&&hi[1]-lo[1]<=1,'Notebook region bounds');
  for(let x=lo[0];x<=hi[0];x++)for(let z=lo[1];z<=hi[1];z++)keys.add(x+','+z);
 }
 need(keys.size>0&&keys.size<=16,'Notebook region budget');
 try{
  for(const key of keys){const [x,z]=key.split(',').map(Number);
   const codec=await EventCodec.load(new URL('./storage/strata_a09_signed_log.wasm',import.meta.url),manifest,[BigInt(x),BigInt(z)]);
   need(hex(codec.world)===world,'A09 WorldId mismatch');
   scopes.set(x+','+z,{codec,box:await IndexedOutbox.open(codec)});
  }
  need(scopes.size>0,'Missing A09 scope');
  return {
   async pending(){const result=[];for(const {codec,box} of scopes.values())for(const e of await box.pending())result.push(displayVerifiedNote(codec,e));return result;},
   async append(feet,text){
    need(feet.length===3&&feet.every(Number.isSafeInteger)&&bounds.filter(({min,max})=>feet.every((v,i)=>v>=min[i]&&v<max[i])).length===1,'Note requires unambiguous canonical room');
    const scope=scopes.get(region(feet).join(','));need(scope,'A09 region missing');
    return displayVerifiedNote(scope.codec,await scope.box.appendNote(feet.map(BigInt),text,1));
   },
   close(){for(const {box} of scopes.values())box.close();}
  };
 }catch(e){for(const {box} of scopes.values())box.close();throw e;}
}
