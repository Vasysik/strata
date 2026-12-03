import {s1 as M} from './s1-state.mjs';
import {inputState} from './s1-input.mjs';
import {Ambience} from './audio.mjs';
import {createExploration} from './district-exploration.mjs';
const $=id=>document.getElementById(id),menu=$('menu'),canvas=$('view'),input=inputState(),audio=new Ambience();
const kind=['','Поселение','Промышленность','Магистраль','Улица','Участок','Строительство','Реконструкция','Закрытие','Упадок'];
const causes=['','Пригодность территории','Спрос','Ресурсы','Доступность','Обслуживание','Истощение','Замещение'];
const objectives=['Ожидание появления','Исследуйте улицу и найдите вход','Войдите на лестницу','Поднимитесь к комнате','Изучите историческую находку','Запишите наблюдение в блокнот','Вернитесь через проход','Спуститесь по лестнице','Выйдите наружу','Вернитесь на улицу','Маршрут завершён'];
let presence=null;
let runtime,bound,exploration,model=M,run=M.newRun(),playing=false,entered=false,last=0,locked=false,drag=null,sound=false,lastFoot=null,walk=0,storageBlocked=false,saving=false,notebook=null,bootReady=false,stored=[],cellSet=new Set(),lastSample=null,qaTrace=[],qaOverflow=false,qaFrames={count:0,maxGapMs:0,stallFrames:0,lastAt:0,lastTick:-1,lastProgressAt:0};
let settings={fov:60,quality:320,volume:.35,contrast:false,dragLook:false,reduced:matchMedia('(prefers-reduced-motion: reduce)').matches,subtitles:true,keys:['KeyW','KeyA','KeyS','KeyD']};
function add(list,text){const li=document.createElement('li');li.textContent=text;list.append(li);}
function status(text){$('status').textContent=text;}
function error(text){$('error').textContent=text;}
function storageStatus(){ $('storage').textContent='Подписано и сохранено локально: '+stored.length+'. Реплицировано: 0. Сеть отключена.'; }
const cell=p=>Math.floor(p[0]/1000)+','+Math.floor(p[2]/1000);
const routeDiscovery=()=>run.phase===4&&run.room===bound?.route?.room;
const canDiscover=()=>!!exploration&&(routeDiscovery()||exploration.canDiscover());
const canNote=()=>!!exploration&&exploration.canNote()&&stored.length<128;
function showMap(){const p=run.feet,grid=$('map');grid.replaceChildren();if(!p){$('map-info').textContent='Сначала войдите в мир.';return;}
 const [cx,cz]=cell(p).split(',').map(Number),marked=new Set(stored.map(n=>cell(n.feet)));$('map-info').textContent='Посещено '+cellSet.size+' клеток · X '+p[0]+' / Z '+p[2]+' см';
 for(let z=cz-5;z<=cz+5;z++)for(let x=cx-5;x<=cx+5;x++){const k=x+','+z,e=document.createElement('span');if(cellSet.has(k))e.classList.add('seen');if(marked.has(k)){e.classList.add('marker');e.textContent='•';}if(x===cx&&z===cz){e.classList.add('here');e.textContent='@';}grid.append(e);}
}
function showNotes(){const list=$('notes');list.replaceChildren();for(const n of stored)add(list,'['+n.feet.join(', ')+' см] '+n.text+' · подписано локально · реплик 0');$('save-note').disabled=!bound||!notebook||storageBlocked||saving||!canNote();}
function showHistory(){const list=$('history');list.replaceChildren();const found=exploration?.history();if(!found){add(list,'Свидетельства открываются при посещении здания.');return;}add(list,'Исследовано зданий: '+exploration.discovered().length+' · Возраст: '+(found.age??'не установлен')+' · '+(found.abandoned?'заброшено':'историческое состояние'));for(const e of found.history)add(list,typeof e.kind==='string'?'Эпоха '+e.epoch+' · '+e.kind+' · '+e.id:e.era+' ('+e.year+') · '+kind[e.kind]+' · '+causes[e.cause]+' · '+e.id);}
function showSettings(){for(const k of ['fov','quality','volume'])$(k).value=settings[k];for(const k of ['contrast','reduced','subtitles','dragLook'])$(k).checked=settings[k];settings.keys.forEach((v,i)=>$('key'+i).value=v);}
function tab(name){for(const x of menu.querySelectorAll('section'))x.hidden=x.id!=='tab-'+name;if(name==='atlas')showMap();if(name==='notebook')showNotes();if(name==='history')showHistory();if(name==='settings')showSettings();$('route-status').textContent='Исследуйте город в своём темпе. История открывается в посещённых зданиях.';}
function safePause(name='home'){
 playing=false;input.clear();last=0;drag=null;qaFrames.lastAt=0;try{runtime?.pause();}catch(e){error(e.message);}
 if(document.pointerLockElement===canvas)document.exitPointerLock();$('hud').hidden=true;$('touch').hidden=true;
 audio.updateS1(settings,true,null);if(!menu.open)menu.showModal();$('play').textContent=entered?'ПРОДОЛЖИТЬ':'ВОЙТИ В МИР';tab(name);
}
function play(){
 if(!bound||!runtime||saving||$('play').disabled)return;
 try{runtime.setQuality(settings.quality);input.enable();runtime.resume();entered=true;playing=true;last=0;lastFoot=null;walk=0;if(menu.open)menu.close();$('hud').hidden=false;$('touch').hidden=false;canvas.focus();if(!settings.dragLook&&!matchMedia('(pointer:coarse)').matches){try{canvas.requestPointerLock?.()?.catch?.(()=>{});}catch{}}}
 catch(e){safePause();error(e.message);}
}
function configure(){
 const keys=[0,1,2,3].map(i=>$('key'+i).value.trim());input.remap(keys);
 settings={keys,fov:Number($('fov').value),quality:Number($('quality').value),volume:Number($('volume').value),contrast:$('contrast').checked,dragLook:$('dragLook').checked,reduced:$('reduced').checked,subtitles:$('subtitles').checked};
 document.body.classList.toggle('high',settings.contrast);runtime?.setQuality(settings.quality);if(!settings.subtitles)$('caption').textContent='';
}
$('play').onclick=play;$('pause').onclick=()=>safePause();$('journal').onclick=()=>safePause('notebook');for(const b of menu.querySelectorAll('[data-tab]'))b.onclick=()=>tab(b.dataset.tab);
menu.addEventListener('cancel',e=>{e.preventDefault();if(entered)play();});
$('settings-form').onsubmit=e=>{e.preventDefault();try{configure();error('');}catch(e){error(e.message);}};
$('sound').onclick=async()=>{if(sound){sound=false;$('sound').textContent='Включить звук';audio.updateS1(settings,true,null);return;}try{await audio.start();sound=true;$('sound').textContent='Выключить звук';}catch(e){error(e.message);}};
document.addEventListener('keydown',e=>{if(!playing)return;if(e.code==='KeyF'&&!e.repeat&&!$('discover').hidden){e.preventDefault();$('discover').click();return;}if(e.code==='Escape'||e.code==='KeyM'||e.code==='KeyN'){e.preventDefault();safePause(e.code==='KeyM'?'atlas':e.code==='KeyN'?'notebook':'home');return;}if(e.ctrlKey||e.altKey||e.metaKey)return;if(settings.keys.includes(e.code)||['ShiftLeft','ShiftRight','KeyC','KeyE','KeyQ','Space'].includes(e.code)){e.preventDefault();input.down(e.code);}});
document.addEventListener('keyup',e=>input.up(e.code));
window.addEventListener('blur',()=>{if(playing)safePause();});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&playing)safePause();});
document.addEventListener('pointerlockchange',()=>{const was=locked;locked=document.pointerLockElement===canvas;if(was&&!locked&&playing)safePause();});
document.addEventListener('mousemove',e=>{if(playing&&locked)input.look(e.movementX,e.movementY);});
// Explicit drag mode is a normal desktop setting, not a QA-only pose hook.
canvas.addEventListener('pointerdown',e=>{
 if(!playing||locked||e.button!==0)return;
 e.preventDefault();canvas.focus({preventScroll:true});drag={id:e.pointerId,x:e.clientX,y:e.clientY};
 try{canvas.setPointerCapture(e.pointerId);}catch{}
});
document.addEventListener('pointermove',e=>{
 if(drag?.id!==e.pointerId||!playing||locked)return;
 if(e.pointerType==='mouse'&&!(e.buttons&1)){drag=null;return;}
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y;input.look(dx,dy);drag={id:e.pointerId,x:e.clientX,y:e.clientY};
},true);
for(const type of ['pointerup','pointercancel'])document.addEventListener(type,e=>{if(drag?.id===e.pointerId)drag=null;},true);
canvas.addEventListener('lostpointercapture',e=>{if(drag?.id===e.pointerId&&!(e.buttons&1))drag=null;});
for(const b of document.querySelectorAll('[data-action]')){b.addEventListener('pointerdown',e=>{if(!playing)return;e.preventDefault();b.setPointerCapture(e.pointerId);input.pointer(e.pointerId,b.dataset.action);});for(const type of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(type,e=>input.release(e.pointerId));}
$('discover').onclick=()=>{try{if(!canDiscover())return;exploration.discover();if(routeDiscovery())run=M.discover(bound,run);safePause('history');}catch(e){safePause();error(e.message);}};
$('note-form').onsubmit=async e=>{
 e.preventDefault();if(saving||storageBlocked||!notebook||playing||!canNote())return;
 let next=run,draft;try{const text=$('note').value.trim();if(!text)throw Error('Введите наблюдение.');if(run.phase===5&&run.room===bound.route?.room){next=M.note(bound,run,text);draft=next.notes.at(-1);}else draft={feet:exploration.current().feet,text};}catch(e){error(e.message);return;}saving=true;showNotes();$('play').disabled=true;
 try{
  const committed=await notebook.append(draft.feet,draft.text);
  // Only successful A09 IDB transaction completion advances the route. No unsigned fallback.
  stored.push(committed);if(next!==run)run={...next,notes:[...next.notes.slice(0,-1),committed]};
  $('note').value='';storageStatus();error('');
 }catch(e){storageBlocked=true;$('storage').textContent='Подписанное сохранение не подтверждено. Перезагрузите, чтобы проверить локальную историю.';error(e.message);}
 finally{saving=false;$('play').disabled=false;showNotes();$('route-status').textContent=objectives[run.phase];}
};
$('export').onclick=()=>{if(!bound||saving)return;const url=URL.createObjectURL(new Blob([JSON.stringify({...(bound.canonicalWorld===false?{canonicalWorld:false,contextId:bound.contextId,sourceWorld:bound.sourceWorld}:{world:bound.world}),replicated:0,notes:stored},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='strata-s1-signed-notebook.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
function frame(now){
 if(playing){
  if(qaEnabled){const gap=qaFrames.lastAt?now-qaFrames.lastAt:0;qaFrames.count++;qaFrames.maxGapMs=Math.max(qaFrames.maxGapMs,gap);if(gap>250)qaFrames.stallFrames++;qaFrames.lastAt=now;}
  try{const sample=input.sample(last?Math.round((now-last)*1e6):0);last=now;
   const snapshot=runtime.advance(sample);lastSample={yaw:sample.yaw,pitch:sample.pitch};if(!snapshot){requestAnimationFrame(frame);return;}const previous=run.lastTick;run=model.observe(bound,run,snapshot);exploration.observe(snapshot);if(qaEnabled&&run.lastTick!==previous){qaFrames.lastTick=run.lastTick;qaFrames.lastProgressAt=now;if(qaTrace.length<120000)qaTrace.push({tick:run.lastTick,feet:[...run.feet],phase:run.phase,room:run.room,planHash:run.planHash??bound.planHash??null,grounded:snapshot.grounded,portalEvents:snapshot.portalEvents??[],crossings:snapshot.crossings.map(e=>({...e}))});else qaOverflow=true;}
   runtime.draw({snapshot,yaw:sample.yaw,pitch:sample.pitch,fov:settings.fov,reducedMotion:settings.reduced});
   presence?.observe();runtime.observePresence?.();
   const k=cell(run.feet);if(cellSet.size<4096)cellSet.add(k);
   $('objective').textContent=canDiscover()?'Изучите историю этого здания (F)':canNote()?'Место исследовано · N — блокнот':'Свободное исследование';$('discover').hidden=!canDiscover();
   if(lastFoot){walk+=Math.hypot(run.feet[0]-lastFoot[0],run.feet[2]-lastFoot[2]);if(walk>=135){walk=0;const material=({1:'concrete',2:'concrete',3:'gravel',4:'metal',5:'metal',6:'concrete'})[snapshot.material];if(snapshot.grounded&&material&&sound){audio.stepProfile(snapshot.acoustic);if(settings.subtitles)$('caption').textContent='[Шаги · '+material+']';}}}
   lastFoot=run.feet;audio.updateS1(settings,!sound,snapshot.acoustic);
  }catch(e){safePause();$('play').disabled=true;error('S1 остановлен: '+e.message);}
 }
 requestAnimationFrame(frame);
}
async function boot(){
 menu.showModal();
 try{
  const result=await fetch('./scene.json');if(!result.ok)throw Error('Общий пакет S1 отсутствует');
  const raw=await result.text();if(raw.length>1000000)throw Error('Scene metadata too large');const scene=JSON.parse(raw);
  const h=await fetch('./history.json');if(!h.ok)throw Error('A04 history absent');const data=await h.text();if(data.length>64*1024*1024)throw Error('History too large');
  const graph=JSON.parse(data);
  const {openS1}=await import('./runtime.mjs');if(typeof openS1!=='function')throw Error('Producer runtime absent');
  runtime=await openS1({canvas,scene});for(const f of ['metadata','advance','draw','pause','resume','setQuality'])if(typeof runtime[f]!=='function')throw Error('Missing producer API '+f);
  // metadata() must be derived from loaded A01/A02/A07/A06 data, not echoed from scene.json.
  const actual=await runtime.metadata();
  if(scene.stage==='dev-city-offline'){
   if(actual.stage!==scene.stage||actual.canonicalWorld!==false||actual.contextId!==scene.contextId||actual.sourceWorld!==scene.sourceWorld||actual.citySha256!==scene.citySha256||actual.grammarSha256!==scene.grammarSha256||actual.planCount!==63)throw Error('Development city receipt mismatch');
   const {cityModel,createCityExploration}=await import('./city-exploration.mjs');model=cityModel;run=model.newRun();bound=actual;
   exploration=createCityExploration(bound,graph,runtime.explorationPlans());
  }else{
   bound=M.bind(actual,graph);const expected=M.bind(scene,graph);
   const sameHashes=(a,b)=>a.length===b.length&&a.every(v=>b.includes(v));
   if(actual.world!==scene.world||bound.planHash!==expected.planHash||bound.parcel!==expected.parcel||bound.building!==expected.building||actual.materials.atlasHash!==scene.materials.atlasHash||!sameHashes(actual.render.terrainHashes,scene.render.terrainHashes)||['entryPortal','stairPortal','roomPortal','room'].some(k=>bound.route[k]!==expected.route[k])||bound.route.spawnFeet.some((v,i)=>v!==expected.route.spawnFeet[i]))throw Error('Loaded producer scene differs from packaged scene');
   exploration=createExploration(bound.world,graph,runtime.explorationPlans());
  }
  const v=runtime.initialView?.();if(v)input.orient(v.yaw,v.pitch);runtime.pause();notebook=await runtime.openNotebook();stored=await notebook.pending();exploration.restore(stored);bootReady=true;showSettings();$('play').disabled=false;
  if(scene.closedDevelopmentPresence&&bound.canonicalWorld===false&&location.hostname==='127.0.0.1'&&location.protocol==='http:'){
   const script=async name=>{const el=document.createElement('script');el.src='./a08/'+name;await new Promise((ok,no)=>{el.onload=ok;el.onerror=no;document.head.append(el);});};
   try{await script('client.js');await script('codec.js');const {installPresence}=await import('./a08/presence.mjs');presence=installPresence(runtime,bound.contextId);}catch(e){console.warn('Closed DEV presence unavailable',e.message);}
  }
  status(bound.canonicalWorld===false?'DEV-CITY-v1 · 63 здания · локальный неофициальный контекст · offline':'Rust/WASM · WebGL2 · offline. Сеть не подключена.');storageStatus();
 }catch(e){try{notebook?.close();runtime?.dispose?.();}catch{}bootReady=false;bound=null;status('S1 недоступен: отсутствует или несовместима обязательная подсистема.');error(e.message);$('play').disabled=true;}
 requestAnimationFrame(frame);
}
// Read-only evidence probe, enabled only for QA. It cannot change inputs, pose or route.
const qaEnabled=new URLSearchParams(location.search).get('qa')==='1';
if(qaEnabled){window.STRATA_S1_TRACE=(limit=120000)=>{if(!Number.isInteger(limit)||limit<1||limit>120000)throw Error('trace read limit');return {overflow:qaOverflow,samples:qaTrace.slice(-limit).map(s=>({...s,feet:[...s.feet],crossings:s.crossings.map(e=>({...e}))}))};};window.STRATA_S1_QA=()=>({ready:bootReady&&!!bound&&!!notebook,playing,world:bound?.world??null,planHash:run.planHash??bound?.planHash??null,contextId:bound?.contextId??null,sourceWorld:bound?.sourceWorld??null,canonicalWorld:bound?.canonicalWorld??true,phase:run.phase,feet:run.feet?[...run.feet]:null,tick:run.lastTick,view:lastSample?{...lastSample}:null,room:run.room,engine:runtime?.evidence?.()??null,notes:stored.length,signed:stored.map(n=>({id:n.id,counter:n.counter,frameHex:n.frameHex,replicated:n.replicated})),replicated:0,discoveries:exploration?.discovered().map(b=>b.planHash)??[]});window.STRATA_S1_GPU_AUDIT=()=>runtime.auditGpu();window.STRATA_CITY_PERFORMANCE=()=>runtime.performance?.()??null;window.STRATA_CITY_HORIZON=()=>runtime.auditHorizon?.()??null;window.STRATA_A08_QA=()=>presence?.snapshot()??null;window.STRATA_S1_STREAM=()=>runtime.streamEvidence?.()??null;window.STRATA_S1_HEARTBEAT=()=>({now:performance.now(),...qaFrames,stream:runtime.streamHeartbeat?.()??null,playing,visibility:document.visibilityState,focus:document.hasFocus()});}
boot();
