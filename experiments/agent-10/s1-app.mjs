import {s1 as M} from './s1-state.mjs';
import {inputState} from './s1-input.mjs';
import {Ambience} from './audio.mjs';
const $=id=>document.getElementById(id),menu=$('menu'),canvas=$('view'),input=inputState(),audio=new Ambience();
const kind=['','Поселение','Промышленность','Магистраль','Улица','Участок','Строительство','Реконструкция','Закрытие','Упадок'];
const causes=['','Пригодность территории','Спрос','Ресурсы','Доступность','Обслуживание','Истощение','Замещение'];
const objectives=['Ожидание появления','Исследуйте улицу и найдите вход','Войдите на лестницу','Поднимитесь к комнате','Изучите историческую находку','Запишите наблюдение в блокнот','Вернитесь через проход','Спуститесь по лестнице','Выйдите наружу','Вернитесь на улицу','Маршрут завершён'];
let runtime,bound,run=M.newRun(),playing=false,entered=false,last=0,locked=false,drag=null,sound=false,lastFoot=null,walk=0,storageBlocked=false,stored=[],cellSet=new Set(),lastSample=null,qaTrace=[],qaOverflow=false;
let settings={fov:60,quality:320,volume:.35,contrast:false,reduced:matchMedia('(prefers-reduced-motion: reduce)').matches,subtitles:true,keys:['KeyW','KeyA','KeyS','KeyD']};
function add(list,text){const li=document.createElement('li');li.textContent=text;list.append(li);}
function status(text){$('status').textContent=text;}
function error(text){$('error').textContent=text;}
function localKey(){return 'strata:a10:s1:drafts:'+bound.world;}
function loadLocal(){
 try{const raw=localStorage.getItem(localKey());if(raw!==null){if(raw.length>250000)throw Error('Storage limit');const v=JSON.parse(raw);
 if(!Array.isArray(v)||v.length>128||v.some(n=>!n||n.world!==bound.world||n.parcel!==bound.parcel||n.history!==bound.history.at(-1).id||n.status!=='unsigned-local-draft'||!Array.isArray(n.feet)||n.feet.length!==3||!n.feet.every(Number.isSafeInteger)||typeof n.text!=='string'||!n.text.trim()||new TextEncoder().encode(n.text).length>998||/[\u0000-\u001f\u007f-\u009f]/.test(n.text)))throw Error('Invalid drafts');stored=v.map(n=>({world:n.world,parcel:n.parcel,history:n.history,feet:[...n.feet],text:n.text,status:n.status}));}}
 catch{storageBlocked=true;$('storage').textContent='Локальные данные повреждены или недоступны; исходная запись сохранена без изменений.';}
}
function persist(){
 if(!bound||storageBlocked)return false;
 try{localStorage.setItem(localKey(),JSON.stringify(stored));$('storage').textContent='Черновики сохранены локально. Подписанных событий: 0.';return true;}
 catch{$('storage').textContent='Запись не подтверждена. Экспортируйте блокнот.';return false;}
}
const cell=p=>Math.floor(p[0]/10000)+','+Math.floor(p[2]/10000);
function showMap(){const p=run.feet,grid=$('map');grid.replaceChildren();if(!p){$('map-info').textContent='Сначала войдите в мир.';return;}
 const [cx,cz]=cell(p).split(',').map(Number),marked=new Set(stored.map(n=>cell(n.feet)));$('map-info').textContent='Посещено '+cellSet.size+' клеток · X '+p[0]+' / Z '+p[2]+' см';
 for(let z=cz-5;z<=cz+5;z++)for(let x=cx-5;x<=cx+5;x++){const k=x+','+z,e=document.createElement('span');if(cellSet.has(k))e.classList.add('seen');if(marked.has(k)){e.classList.add('marker');e.textContent='•';}if(x===cx&&z===cz){e.classList.add('here');e.textContent='@';}grid.append(e);}
}
function showNotes(){const list=$('notes');list.replaceChildren();for(const n of stored)add(list,'['+n.feet.join(', ')+' см] '+n.text+' · локальный черновик');$('save-note').disabled=!bound||!run.discovered||run.phase<5||stored.length>=128;}
function showHistory(){const list=$('history');list.replaceChildren();if(!run.discovered){add(list,'Свидетельства открываются при посещении комнаты.');return;}for(const e of bound.history)add(list,e.era+' ('+e.year+') · '+kind[e.kind]+' · '+causes[e.cause]+' · '+e.id);}
function showSettings(){for(const k of ['fov','quality','volume'])$(k).value=settings[k];for(const k of ['contrast','reduced','subtitles'])$(k).checked=settings[k];settings.keys.forEach((v,i)=>$('key'+i).value=v);}
function tab(name){for(const x of menu.querySelectorAll('section'))x.hidden=x.id!=='tab-'+name;if(name==='atlas')showMap();if(name==='notebook')showNotes();if(name==='history')showHistory();if(name==='settings')showSettings();$('route-status').textContent=objectives[run.phase];}
function safePause(name='home'){
 playing=false;input.clear();last=0;drag=null;try{runtime?.pause();}catch(e){error(e.message);}
 if(document.pointerLockElement===canvas)document.exitPointerLock();$('hud').hidden=true;$('touch').hidden=true;
 audio.updateS1(settings,true,null);if(!menu.open)menu.showModal();$('play').textContent=entered?'ПРОДОЛЖИТЬ':'ВОЙТИ В МИР';tab(name);
}
function play(){
 if(!bound||!runtime||$('play').disabled)return;
 try{runtime.setQuality(settings.quality);input.enable();runtime.resume();entered=true;playing=true;last=0;lastFoot=null;walk=0;if(menu.open)menu.close();$('hud').hidden=false;$('touch').hidden=false;canvas.focus();if(!matchMedia('(pointer:coarse)').matches){try{canvas.requestPointerLock?.()?.catch?.(()=>{});}catch{}}}
 catch(e){safePause();error(e.message);}
}
function configure(){
 const keys=[0,1,2,3].map(i=>$('key'+i).value.trim());input.remap(keys);
 settings={keys,fov:Number($('fov').value),quality:Number($('quality').value),volume:Number($('volume').value),contrast:$('contrast').checked,reduced:$('reduced').checked,subtitles:$('subtitles').checked};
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
canvas.addEventListener('pointerdown',e=>{if(playing&&!locked){drag={id:e.pointerId,x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId);}});
canvas.addEventListener('pointermove',e=>{if(drag?.id===e.pointerId&&playing){input.look(e.clientX-drag.x,e.clientY-drag.y);drag={id:e.pointerId,x:e.clientX,y:e.clientY};}});
for(const type of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(type,e=>{if(drag?.id===e.pointerId)drag=null;});
for(const b of document.querySelectorAll('[data-action]')){b.addEventListener('pointerdown',e=>{if(!playing)return;e.preventDefault();b.setPointerCapture(e.pointerId);input.pointer(e.pointerId,b.dataset.action);});for(const type of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(type,e=>input.release(e.pointerId));}
$('discover').onclick=()=>{try{run=M.discover(bound,run);safePause('history');}catch(e){safePause();error(e.message);}};
$('note-form').onsubmit=e=>{e.preventDefault();try{if(stored.length>=128)throw Error('Блокнот заполнен');run=M.note(bound,run,$('note').value);stored.push(run.notes.at(-1));persist();$('note').value='';showNotes();error('');}catch(e){error(e.message);}};
$('export').onclick=()=>{if(!bound)return;const url=URL.createObjectURL(new Blob([JSON.stringify({world:bound.world,notes:stored},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='strata-s1-drafts.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
function frame(now){
 if(playing){
  try{const sample=input.sample(last?Math.round((now-last)*1e6):0);last=now;
   const snapshot=runtime.advance(sample);lastSample={yaw:sample.yaw,pitch:sample.pitch};if(!snapshot){requestAnimationFrame(frame);return;}const previous=run.lastTick;run=M.observe(bound,run,snapshot);if(qaEnabled&&run.lastTick!==previous){if(qaTrace.length<120000)qaTrace.push({tick:run.lastTick,feet:[...run.feet],phase:run.phase,room:run.room,grounded:snapshot.grounded,crossings:snapshot.crossings.map(e=>({...e}))});else qaOverflow=true;}
   runtime.draw({snapshot,yaw:sample.yaw,pitch:sample.pitch,fov:settings.fov,reducedMotion:settings.reduced});
   const k=cell(run.feet);if(cellSet.size<4096)cellSet.add(k);
   $('objective').textContent=objectives[run.phase];$('discover').hidden=!(run.phase===4&&run.room===bound.route.room);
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
  const actual=await runtime.metadata();bound=M.bind(actual,graph);
  const expected=M.bind(scene,graph);
  const sameHashes=(a,b)=>a.length===b.length&&a.every(v=>b.includes(v));
  if(actual.world!==scene.world||bound.planHash!==expected.planHash||bound.parcel!==expected.parcel||bound.building!==expected.building||actual.materials.atlasHash!==scene.materials.atlasHash||!sameHashes(actual.render.terrainHashes,scene.render.terrainHashes)||['entryPortal','stairPortal','roomPortal','room'].some(k=>bound.route[k]!==expected.route[k])||bound.route.spawnFeet.some((v,i)=>v!==expected.route.spawnFeet[i]))throw Error('Loaded producer scene differs from packaged scene');
  const v=runtime.initialView?.();if(v)input.orient(v.yaw,v.pitch);runtime.pause();loadLocal();showSettings();$('play').disabled=false;status('Rust/WASM · WebGL2 · offline. Сеть не подключена.');$('storage').textContent=storageBlocked?$('storage').textContent:'Локальный блокнот; A09 не подключён.';
 }catch(e){try{runtime?.pause?.();}catch{}bound=null;status('S1 недоступен: отсутствует или несовместима обязательная подсистема.');error(e.message);$('play').disabled=true;}
 requestAnimationFrame(frame);
}
// Read-only evidence probe, enabled only for QA. It cannot change inputs, pose or route.
const qaEnabled=new URLSearchParams(location.search).get('qa')==='1';
if(qaEnabled){window.STRATA_S1_TRACE=()=>({overflow:qaOverflow,samples:qaTrace.map(s=>({...s,feet:[...s.feet],crossings:s.crossings.map(e=>({...e}))}))});window.STRATA_S1_QA=()=>({ready:!!bound,playing,world:bound?.world??null,planHash:bound?.planHash??null,phase:run.phase,feet:run.feet?[...run.feet]:null,tick:run.lastTick,view:lastSample?{...lastSample}:null,room:run.room,engine:runtime?.evidence?.()??null,notes:stored.length});}
boot();
