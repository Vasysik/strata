// Actual #47 raw producer boundary. Raw site-tested mesh/solids are not A05/A07 records.
const PINNED_COMMIT='254c0f0c2b244caf951609de2bae41d64c1a32bb';
const MAX_BYTES=2*1024*1024;
const id=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const safe=Number.isSafeInteger;
const isVec=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(safe);
const sha=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join('');

export class RawProducerBlocked extends Error{
 constructor(code,message){super(message);this.name='RawProducerBlocked';this.code=code;}
}
const must=(v,c,m)=>{if(!v)throw new RawProducerBlocked(c,m);};
const abi=(v,m)=>must(v,'SUCCESSOR_RAW_ABI_INVALID',m);

export function openRawDevelopmentProducer(pins,{baseURL=location.href,fetchAsset=fetch}={}){
 const here=new URL(baseURL),root=new URL('./',here);
 must(here.protocol==='http:'&&['127.0.0.1','localhost'].includes(here.hostname),
  'SUCCESSOR_DEV_ONLY','Источник вычисления доступен только на локальном DEV-сервере.');
 const known=Object.entries(pins?.parcels??{});
 abi(pins?.schema==='strata-a10-raw-producer-v1'&&pins.producerCommit===PINNED_COMMIT&&
  [pins.archiveSha256,pins.assignmentSha256,pins.planningContextId,pins.natureSha256].every(id)&&
  isVec(pins.region,2)&&pins.region.every(v=>Math.abs(v)<=1000000)&&safe(pins.district)&&pins.district>=0&&pins.district<=31&&
  safe(pins.radiusCm)&&pins.radiusCm>=1&&pins.radiusCm<=100000&&known.length>=1&&known.length<=4&&
  known.every(([parcel,digest])=>id(parcel)&&id(digest)), 'Известные SHA производства не закреплены.');
 const expected=new Map(known);
 const nature=pins.natureSha256;
 async function load(parcel,{signal}={}){
  must(expected.has(parcel),'SUCCESSOR_RAW_PARCEL_UNKNOWN','Участок не закреплён в источнике района.');
  signal?.throwIfAborted();
  const url=new URL('successor-input/raw-exteriors/'+parcel+'.json',root);
  let reader,bytes;
  try{
   const r=await fetchAsset(url,{signal,redirect:'error',cache:'no-store'});
   must(r.ok&&r.body&&r.headers.get('content-type')?.split(';')[0]==='application/json',
    'SUCCESSOR_RAW_PRODUCER_UNAVAILABLE','Запустите локальный сервер действительного генератора района.');
   reader=r.body.getReader();
   const pieces=[];let n=0;
   for(;;){const x=await reader.read();if(x.done)break;n+=x.value.length;
    abi(n<=MAX_BYTES,'Пакет исходной геометрии превышает лимит.');pieces.push(x.value);}
   bytes=new Uint8Array(n);let off=0;for(const p of pieces){bytes.set(p,off);off+=p.length;}
  }catch(e){if(e instanceof RawProducerBlocked||signal?.aborted)throw e;
   throw new RawProducerBlocked('SUCCESSOR_RAW_PRODUCER_UNAVAILABLE','Не удалось получить фактический результат локального генератора.');
  }finally{if(reader){try{await reader.cancel();}finally{reader.releaseLock();}}}
  signal?.throwIfAborted();
  abi(await sha(bytes)===expected.get(parcel),'Полученная геометрия не совпала с проверенным исходным хешем.');
  let value;
  try{value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));}
  catch{throw new RawProducerBlocked('SUCCESSOR_RAW_ABI_INVALID','Ошибочный формат пакета генератора.');}
  const {nonAxisAligned}=inspectRaw(value,parcel,nature);
  return Object.freeze({value,nonAxisAligned,rawBytes:bytes.slice()});
 }
 return Object.freeze({load,parcels:Object.freeze([...expected.keys()])});
}

function convexAndRotated(p){
 const x=p.map(([a,b])=>[BigInt(a),BigInt(b)]);
 let sign=0n,rotated=false;
 for(let i=0;i<4;i++){
  const a=x[i],b=x[(i+1)%4],c=x[(i+2)%4];
  const dx=b[0]-a[0],dz=b[1]-a[1];
  if(dx!==0n&&dz!==0n)rotated=true;
  const t=dx*(c[1]-b[1])-dz*(c[0]-b[0]),s=t>0n?1n:t<0n?-1n:0n;
  abi(s!==0n&&(!sign||sign===s),'Некорректный невыпуклый коллайдер.');sign=s;
 }
 return rotated;
}
function inspectRaw(v,parcel,nature){
 abi(v?.parcel_id===parcel&&v.a05_admission===null&&v.a07_admission===null&&
  v.decision?.parcel_id===parcel&&v.decision.source_nature_sha256===nature&&
  [v.decision.assignment_id,v.decision.decision_id,v.decision.street_id].every(id)&&
  v.decision.engineered_foundation_accepted===false&&v.decision.access?.foot_access_accepted===false&&
  v.draw_double_sided===true,'Неверный участок, исходный рельеф или чужое физическое принятие.');
 const p=v.positions_xzy_cm,t=v.triangles_with_material,s=v.raw_development_collision_solids;
 abi(Array.isArray(p)&&p.length>=3&&p.length<=32768&&p.every(x=>isVec(x,3)&&x.every(v=>Math.abs(v)<=1e9)),
  'Некорректные координаты X,Z,Y.');
 abi(Array.isArray(t)&&t.length>=1&&t.length<=32768&&t.every(tri=>Array.isArray(tri)&&tri.length===4&&
  tri.slice(0,3).every(i=>safe(i)&&i>=0&&i<p.length)&&new Set(tri.slice(0,3)).size===3&&
  typeof tri[3]==='string'&&/^[a-z][a-z-]{0,40}$/.test(tri[3])),
  'Некорректный индекс или материал треугольника.');
 abi(Array.isArray(s)&&s.length>=1&&s.length<=4096,'Отсутствуют исходные коллизионные примитивы.');
 let nonAxisAligned=false;
 for(const solid of s){
  const q=solid?.corners_xz_numerator_cm,y=solid?.y_range_cm;
  abi(solid?.kind==='extruded-quad-xzy'&&solid.xz_denominator===1000000&&
   typeof solid.role==='string'&&/^[a-z][a-z-]{0,40}$/.test(solid.role)&&
   Array.isArray(q)&&q.length===4&&q.every(x=>isVec(x,2))&&isVec(y,2)&&y[0]<y[1],
   'Неподдерживаемый тип исходного коллайдера.');
  nonAxisAligned=convexAndRotated(q)||nonAxisAligned;
 }
 return {nonAxisAligned};
}

export async function assertRawNotPlayable(source){
 // Currently this capability can establish source correctness, never engine admission.
 const results=[];
 for(const p of source.parcels)results.push(await source.load(p));
 const triangles=results.reduce((n,r)=>n+r.value.triangles_with_material.length,0);
 const solids=results.reduce((n,r)=>n+r.value.raw_development_collision_solids.length,0);
 if(results.some(r=>r.nonAxisAligned)){
  throw new RawProducerBlocked('SUCCESSOR_ROTATED_COLLISION_UNADMITTED',
   'Генератор по запросу вычислил '+results.length+' здания: '+triangles+' треугольников, '+solids+
   ' исходных коллайдеров. Поворотные коллизии ещё не приняты A07; рельеф и здания не открыты для игры.');
 }
 throw new RawProducerBlocked('SUCCESSOR_RAW_GEOMETRY_UNADMITTED',
  'Геометрия вычислена ('+triangles+' треугольников), но нет проверенных A05 планов, A03 физического рельефа и A06 материалов.');
}
