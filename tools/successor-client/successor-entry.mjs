import {openGeneratedArchitecture} from './generated-architecture.mjs';
import {openArchitectureAssets} from './architecture-assets.mjs';
import {pins,rawPins,prismPins} from './successor-entry-pins.mjs';
import {openRawDevelopmentProducer,assertRawNotPlayable} from './raw-development-producer.mjs';

export const SUCCESSOR_STAGE='dev-city-successor';
const OLD_TERRAIN='347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b';
const OLD_CITY_PLAN='d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c';
const OLD_CITY='23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70';
const own=o=>{if(o&&typeof o==='object'&&!Object.isFrozen(o)){for(const v of Object.values(o))own(v);Object.freeze(o);}return o;};
const proofSize=a=>a.plan.byteLength+a.meshes.reduce((n,m)=>n+m.bytes.byteLength,0)+a.colliders.reduce((n,c)=>n+c.bytes.byteLength,0);
const id=s=>typeof s==='string'&&/^[0-9a-f]{64}$/.test(s);
export class SuccessorBlocked extends Error{
 constructor(code,message){super(message);this.name='SuccessorBlocked';this.code=code;}
}
const must=(v,c,m)=>{if(!v)throw new SuccessorBlocked(c,m);};
const equal=(a,b)=>a instanceof Uint8Array&&b instanceof Uint8Array&&
 (a===b||a.length===b.length&&a.every((v,i)=>v===b[i]));
const digest=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join('');

export async function prepareSuccessorEntry({
 pageURL=location.href,fetchAsset=fetch,rootPins=pins,rawProducerPins=rawPins,prismPilotPins=prismPins,importSource=loadSource
}={}){
 const here=new URL(pageURL);
 must(here.protocol==='http:'&&['127.0.0.1','localhost','[::1]'].includes(here.hostname),
  'SUCCESSOR_DEV_ONLY','Новый мир доступен только на локальном DEV-сервере.');
 if(!rootPins&&rawProducerPins){
  const raw=openRawDevelopmentProducer(rawProducerPins,{baseURL:pageURL,fetchAsset});
  if(prismPilotPins){
   const {makePrismEntry}=await import('./successor-prism-runtime.mjs');
   return makePrismEntry({raw,pins:prismPilotPins,pageURL,fetchAsset});
  }
  await assertRawNotPlayable(raw);
 }
 must(rootPins?.schema==='strata-a10-successor-entry-pins-v1'&&id(rootPins.sceneSha256),
  'SUCCESSOR_PRODUCER_MISSING','Нет закреплённого пакета нового мира. Старый город не будет загружен.');
 const path=n=>new URL('./successor-input/'+n,import.meta.url);
 async function read(name,hash,max,code){
  must(id(hash),code,'Нет проверенного источника: '+name);
  let reader,bytes;
  try{
   const r=await fetchAsset(path(name),{redirect:'error'});
   must(r.ok&&r.body,code,'Нет обязательного файла: '+name);
   reader=r.body.getReader();
   const pieces=[];let n=0;
   for(;;){const x=await reader.read();if(x.done)break;n+=x.value.length;
    must(n<=max,code,'Файл превышает лимит: '+name);pieces.push(x.value);}
   bytes=new Uint8Array(n);let off=0;for(const p of pieces){bytes.set(p,off);off+=p.length;}
  }catch(e){
   if(e instanceof SuccessorBlocked)throw e;
   throw new SuccessorBlocked(code,'Невозможно прочитать обязательный файл: '+name);
  }finally{if(reader){try{await reader.cancel();}finally{reader.releaseLock();}}}
  must(await digest(bytes)===hash,code,'Контрольная сумма не совпала: '+name);
  return bytes;
 }
 async function json(name,hash,code){
  const b=await read(name,hash,1024*1024,code);
  try{return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));}
  catch{throw new SuccessorBlocked(code,'Повреждён JSON: '+name);}
 }
 const scene=own(await json('scene.json',rootPins.sceneSha256,'SUCCESSOR_SCENE_INVALID'));
 must(scene?.stage===SUCCESSOR_STAGE&&scene.canonicalWorld===false&&scene.E1===false&&
  scene.closedDevelopmentPresence===false&&scene.horizon===true&&
  [scene.contextId,scene.sourceWorld,scene.natureContextId,scene.planningContextId,scene.citySha256,scene.grammarSha256].every(id)&&
  scene.contextId!==OLD_CITY&&scene.sourceWorld!==OLD_TERRAIN&&scene.citySha256!==OLD_CITY_PLAN&&scene.contextId!==scene.sourceWorld,
  'SUCCESSOR_SCENE_INVALID','Сцена нового мира несовместима или указывает на старый город.');
 const receipts={};
 for(const [kind,name,schema,hash,code] of [
  ['architecture','architecture-receipt.json','strata-a10-successor-architecture-v1',rootPins.architectureSha256,'SUCCESSOR_ARCHITECTURE_MISSING'],
  ['terrain','terrain-receipt.json','strata-a10-successor-terrain-v1',rootPins.terrainSha256,'SUCCESSOR_TERRAIN_MISSING'],
  ['materials','materials-receipt.json','strata-a10-successor-materials-v1',rootPins.materialsSha256,'SUCCESSOR_MATERIALS_MISSING']
 ]){
  const p=await json(name,hash,code);
  must(p?.schema===schema&&p.actual===true&&id(p.payloadSha256)&&
    ['contextId','sourceWorld','natureContextId','planningContextId','citySha256','grammarSha256'].every(k=>p[k]===scene[k]),
   code,'Неподтверждённое происхождение: '+name);
  receipts[kind]=own(p);
 }
 must(id(scene.physics?.admissionSha256)&&id(scene.physics?.controllerSha256),
  'SUCCESSOR_TERRAIN_MISSING','Нет сверенных WASM-модулей физики для нового источника.');
 const sourceBytes=await read('source.mjs',rootPins.sourceModuleSha256,4*1024*1024,'SUCCESSOR_SOURCE_MISSING');
 let module;
 try{module=await importSource(sourceBytes);}
 catch{throw new SuccessorBlocked('SUCCESSOR_SOURCE_INVALID','Не удалось загрузить адаптер производителей нового мира.');}
 must(typeof module?.openVerifiedSuccessorSource==='function','SUCCESSOR_SOURCE_INVALID','Отсутствует вход адаптера производителей.');
 let opened=false,sourceMap=null;
 return Object.freeze({
  scene:Object.freeze(scene),
  async openSource(){
   must(!opened,'SUCCESSOR_SOURCE_INVALID','Сеанс нового мира уже открыт.');opened=true;
   const sourceInputs=await module.openVerifiedSuccessorSource({scene,receipts:Object.freeze(receipts),base:path(''),physics:async(name,hash)=>{
    must(['strata_a07_dev_admission.wasm','strata_a07_controller.wasm'].includes(name),'SUCCESSOR_TERRAIN_MISSING','Unknown A07 input');
    return read(name,hash,16*1024*1024,'SUCCESSOR_TERRAIN_MISSING');
   }});
   must(typeof sourceInputs?.openPlayerSource==='function'&&sourceInputs.codec?.contextId===scene.contextId&&
     typeof sourceInputs?.expectedPlanHash==='function'&&typeof sourceInputs?.resolveGeneratedParcel==='function',
    'SUCCESSOR_SOURCE_INVALID','Нет действительного интерфейса генератора и проверяющего кодека.');
   const adapter=openGeneratedArchitecture({openArchitectureAssets,codec:sourceInputs.codec,
    expectedPlanHash:sourceInputs.expectedPlanHash,resolveGeneratedParcel:sourceInputs.resolveGeneratedParcel,
    contextId:scene.contextId,natureContextId:scene.natureContextId,planningContextId:scene.planningContextId});
   let active=null,proofBytes=0,source=null,closed=false;
   const architecture=Object.freeze({
    async load(parcel,mode,opts){
     const result=await adapter.load(parcel,mode,opts);
     if(active&&mode==='complete'){
      must(active.size<64||active.has(result.sourceHash),'SUCCESSOR_WINDOW_INVALID','Слишком много планов в физическом окне.');
      must(!active.has(result.sourceHash),'SUCCESSOR_WINDOW_INVALID','Дублированный план физического окна.');
      proofBytes+=proofSize(result);
      must(proofBytes<=24*1024*1024,'SUCCESSOR_WINDOW_INVALID','Превышен лимит доказательства физического окна.');
      active.set(result.sourceHash,structuredClone(result));
     }
     return result;
    },
    stats:adapter.stats
   });
   function close(){
    if(closed)return;closed=true;adapter.close();
    try{source?.close?.();}finally{sourceInputs.close?.();}
   }
   try{
    source=await sourceInputs.openPlayerSource({architecture});
    must(source?.catalog?.contextId===scene.contextId&&source.catalog.citySha256===scene.citySha256&&
     source.catalog.grammarSha256===scene.grammarSha256&&
     Array.isArray(source.catalog.spawn)&&source.catalog.spawn.length===3&&source.catalog.spawn.every(Number.isSafeInteger)&&
     Array.isArray(source.origin)&&source.origin.length===3&&source.origin.every(Number.isSafeInteger)&&
     typeof source.build==='function'&&typeof source.verifyAudit==='function'&&typeof source.windowKey==='function'&&
     typeof source.createExploration==='function'&&typeof source.horizonProvider?.candidates==='function'&&
     typeof source.horizonProvider?.load==='function',
     'SUCCESSOR_SOURCE_INVALID','Источник не совместим с существующими рендером, физикой и историей.');
    sourceMap=typeof source.showMap==='function'?source.showMap.bind(source):null;
    return {
     ...source, close,
     async build(feet,revision,previous){
      must(!active&&!closed,'SUCCESSOR_WINDOW_INVALID','Невозможно открыть проверку физического окна.');
      active=new Map();proofBytes=0;
      try{
       const window=await source.build(feet,revision,previous);
       const plans=window?.physics?.plans, records=window?.render?.records;
       must(Array.isArray(plans)&&Array.isArray(records)&&Array.isArray(window.physics.tiles)&&window.physics.tiles.length>0&&
        (!previous?plans.length>0&&active.size>0:true)&&plans.length===active.size&&new Set(plans.map(p=>p.hash)).size===plans.length,
        'SUCCESSOR_WINDOW_INVALID','Нет полного фактического окна планов и коллизий.');
       for(const p of plans){
        const admitted=active.get(p.hash),rendered=records.filter(r=>r.kind===6&&r.sourceHash===p.hash&&r.near===true);
        must(admitted&&equal(p.bytes,admitted.plan)&&p.colliders?.length===admitted.colliders.length&&
         p.colliders.every((c,i)=>c.hash===admitted.colliders[i].hash&&equal(c.bytes,admitted.colliders[i].bytes))&&
         rendered.length===admitted.meshes.length&&new Set(rendered.map(r=>r.meshHash)).size===rendered.length&&
         rendered.every(r=>{const m=admitted.meshes.find(m=>m.hash===r.meshHash);
          return m&&m.part===r.part&&equal(m.bytes,r.bytes)&&equal(admitted.plan,r.source?.bytes);}),
         'SUCCESSOR_WINDOW_INVALID','Рендер и физика не используют одни проверенные данные здания.');
       }
       must(records.every(r=>r.kind!==6||r.near!==true||active.has(r.sourceHash)),
        'SUCCESSOR_WINDOW_INVALID','Ближний рендер содержит неподтверждённое здание.');
       return window;
      }finally{active=null;}
     },
     horizonProvider:{
      candidates:source.horizonProvider.candidates.bind(source.horizonProvider),
      async load(candidate,signal){
       const accepted=new Map();let proofBytes=0;
       const exteriorOnly=async parcel=>{
        const result=await architecture.load(parcel,'exterior',{signal});
        must(!accepted.has(result.sourceHash)&&accepted.size<8,'SUCCESSOR_WINDOW_INVALID','Дублированный или слишком широкий пакет горизонта.');
        proofBytes+=proofSize(result);must(proofBytes<=8*1024*1024,'SUCCESSOR_WINDOW_INVALID','Превышен лимит пакета горизонта.');
        accepted.set(result.sourceHash,structuredClone(result));return result;
       };
       const value=await source.horizonProvider.load(candidate,signal,{loadExterior:exteriorOnly});
       must(Array.isArray(value?.spec?.records)&&value.spec.records.every(r=>{
        if(r.kind!==6)return true;
        const a=accepted.get(r.sourceHash),m=a?.meshes.find(m=>m.hash===r.meshHash);
        return r.near===false&&r.part==='exterior'&&m?.part==='exterior'&&equal(m.bytes,r.bytes)&&equal(a.plan,r.source?.bytes);
       }),'SUCCESSOR_WINDOW_INVALID','Горизонт содержит неподтверждённый или внутренний меш.');
       return value;
      }
     }
    };
   }catch(e){close();throw e;}
  },
  readPhysics(name,hash){
   must(['strata_a07_dev_admission.wasm','strata_a07_controller.wasm'].includes(name),'SUCCESSOR_TERRAIN_MISSING','Unknown A07 input');
   return read(name,hash,16*1024*1024,'SUCCESSOR_TERRAIN_MISSING');
  },
  showMap(feet,notes){return sourceMap?sourceMap(feet,notes):false;}
 });
}
async function loadSource(bytes){
 const url=URL.createObjectURL(new Blob([bytes],{type:'text/javascript'}));
 try{return await import(url);}finally{URL.revokeObjectURL(url);}
}
