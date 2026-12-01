import {preview as M} from './preview-state.mjs';
import {Ambience} from './audio.mjs';
const $=id=>document.getElementById(id), E=window.A10_ENGINE, menu=$('menu'), view=$('view'), audio=new Ambience();
const dirs=['KeyW','KeyA','KeyS','KeyD'], pressed=new Set(), touchKeys=new Map();
let s=M.fresh(), playing=false, entered=false, saved=false, storageBlocked=false, sound=false, lastPose=null, walkDistance=0, lastSample=0, drag=null, archiveLoaded=false;
const notice=t=>{$('notice').textContent=t;};
try{const raw=localStorage.getItem(M.storageKey);if(raw!==null){s=M.decode(raw);saved=true;}}
catch{storageBlocked=true;notice('Локальные данные повреждены или недоступны. Исходная запись не будет перезаписана.');}
function persist(){saved=false;if(!storageBlocked){try{localStorage.setItem(M.storageKey,JSON.stringify(M.validate(s)));saved=true;}catch{notice('Локальная запись не подтверждена; экспортируйте журнал.');}}}
function status(){ $('storage-status').textContent='Локально: '+(saved?'сохранено':'не подтверждено')+' · offline · реплик: 0';$('renderer-status').textContent=E.renderer+' / '+E.core+' / не C1';}
function li(list,t){const item=document.createElement('li');item.textContent=t;list.append(item);}
function map(){
 const p=E.pose,[cx,cz]=M.cell(p.x,p.z).split(',').map(Number), seen=new Set(s.cells),trail=new Set(s.route),markers=new Set(s.notes.map(n=>M.cell(n.x,n.z)));
 $('atlas-info').textContent='Посещено клеток: '+s.cells.length+' · координаты: '+p.x.toFixed(1)+', '+p.z.toFixed(1)+' м · север сверху.';
 const grid=$('atlas-grid');grid.replaceChildren();
 for(let z=cz-5;z<=cz+5;z++)for(let x=cx-5;x<=cx+5;x++){const k=x+','+z,el=document.createElement('span');if(seen.has(k))el.classList.add('seen');if(trail.has(k))el.classList.add('trail');if(markers.has(k)){el.classList.add('marker');el.textContent='•';}if(x===cx&&z===cz){el.classList.add('current');el.textContent='@';}grid.append(el);}
}
function notes(){const list=$('notes');list.replaceChildren();for(const n of s.notes)li(list,'['+n.x.toFixed(1)+', '+n.y.toFixed(1)+', '+n.z.toFixed(1)+' м] '+n.text);$('save-note').disabled=!entered;}
function settings(){for(const k of ['fov','pixel','volume'])$(k).value=s.settings[k];for(const k of ['contrast','reduced','subtitles'])$(k).checked=s.settings[k];s.settings.keys.forEach((v,i)=>$('key'+i).value=v);$('fov-value').textContent=s.settings.fov+'°';}
function apply(){E.fov(s.settings.fov);E.quality(s.settings.pixel);document.body.classList.toggle('high',s.settings.contrast);audio.updateExterior(s.settings,!playing||!sound);if(!s.settings.subtitles)$('sound-caption').textContent='';}
async function archive(){
 if(archiveLoaded)return;archiveLoaded=true;
 try{const response=await fetch('./history.json',{cache:'no-store'});if(!response.ok)throw Error('HTTP '+response.status);const raw=await response.text();if(raw.length>2000000)throw Error('Archive too large');const events=M.archive(JSON.parse(raw));$('archive-status').textContent='Загружено событий A04: '+events.length+'. Отображаются первые 200.';for(const e of events.slice(0,200))li($('archive-list'),e.era+' / поселение '+e.town+' / '+e.typology+' / '+e.cause+' / событие '+e.id+(e.predecessor!==null?' ← '+e.predecessor:''));}
 catch(e){$('archive-status').textContent='Экспорт A04 отсутствует или несовместим. '+e.message;archiveLoaded=false;}
}
function tab(name){for(const section of menu.querySelectorAll('section'))section.hidden=section.id!=='tab-'+name;if(name==='atlas')map();if(name==='journal')notes();if(name==='settings')settings();if(name==='archive')archive();status();}
function input(){if(!playing){E.input([]);return;}const codes=dirs.filter((_,i)=>pressed.has(s.settings.keys[i])||[...touchKeys.values()].includes(i));if(pressed.has('ShiftLeft')||pressed.has('ShiftRight'))codes.push('ShiftLeft');E.input(codes);}
function clear(){pressed.clear();touchKeys.clear();drag=null;E.input([]);}
function pause(name='home'){playing=false;clear();E.pause();if(document.pointerLockElement===view)document.exitPointerLock();$('hud').hidden=true;$('touch').hidden=true;audio.updateExterior(s.settings,true);if(!menu.open)menu.showModal();$('play').textContent=entered?'ПРОДОЛЖИТЬ':'ВОЙТИ В МИР';tab(name);}
function play(){if(menu.open)menu.close();entered=true;playing=true;clear();E.start();$('hud').hidden=false;$('touch').hidden=false;view.focus();lastPose=E.pose;walkDistance=0;lastSample=0;s=M.observe(s,lastPose);persist();apply();if(!matchMedia('(pointer:coarse)').matches){try{view.requestPointerLock?.()?.catch?.(()=>{});}catch{}}}
$('play').onclick=play;$('open-menu').onclick=()=>pause();$('open-notes').onclick=()=>pause('journal');for(const b of menu.querySelectorAll('[data-tab]'))b.onclick=()=>tab(b.dataset.tab);
menu.addEventListener('cancel',e=>{e.preventDefault();if(entered)play();});
document.addEventListener('keydown',e=>{if(!playing)return;if(e.code==='Escape'){e.preventDefault();pause();return;}if(e.code==='KeyM'||e.code==='KeyN'){e.preventDefault();pause(e.code==='KeyM'?'atlas':'journal');return;}if(e.ctrlKey||e.altKey||e.metaKey)return;if(s.settings.keys.includes(e.code)||e.code.startsWith('Shift')){e.preventDefault();pressed.add(e.code);input();}});
document.addEventListener('keyup',e=>{pressed.delete(e.code);input();});
window.addEventListener('blur',()=>{if(playing)pause();});document.addEventListener('visibilitychange',()=>{if(document.hidden&&playing)pause();});
let locked=false;document.addEventListener('pointerlockchange',()=>{const was=locked;locked=document.pointerLockElement===view;clear();if(was&&!locked&&playing)pause();});
document.addEventListener('mousemove',e=>{if(playing&&locked)E.look(e.movementX,e.movementY);});
view.addEventListener('pointerdown',e=>{if(!playing||locked)return;drag={id:e.pointerId,x:e.clientX,y:e.clientY};view.setPointerCapture(e.pointerId);});
view.addEventListener('pointermove',e=>{if(!playing||!drag||drag.id!==e.pointerId)return;E.look((e.clientX-drag.x)*1.8,(e.clientY-drag.y)*1.8);drag={id:e.pointerId,x:e.clientX,y:e.clientY};});
for(const event of ['pointerup','pointercancel','lostpointercapture'])view.addEventListener(event,e=>{if(drag?.id===e.pointerId)drag=null;});
for(const b of document.querySelectorAll('[data-move]')){
 b.addEventListener('pointerdown',e=>{if(!playing)return;e.preventDefault();b.setPointerCapture(e.pointerId);touchKeys.set(e.pointerId,Number(b.dataset.move));input();});
 for(const type of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(type,e=>{touchKeys.delete(e.pointerId);input();});
}
$('fov').oninput=()=>{$('fov-value').textContent=$('fov').value+'°';};
$('settings-form').onsubmit=e=>{e.preventDefault();try{const v={fov:Number($('fov').value),pixel:Number($('pixel').value),volume:Number($('volume').value),contrast:$('contrast').checked,reduced:$('reduced').checked,subtitles:$('subtitles').checked,keys:dirs.map((_,i)=>$('key'+i).value.trim())};s=M.validate({...s,settings:v});persist();apply();status();notice('Настройки применены.');}catch{notice('Недопустимые параметры или повторяющиеся клавиши.');}};
$('audio-toggle').onclick=async()=>{if(sound){sound=false;$('audio-toggle').textContent='Включить звук';apply();return;}try{await audio.start();sound=true;$('audio-toggle').textContent='Выключить звук';apply();}catch(e){notice('Звук недоступен: '+e.message);}};
$('note-form').onsubmit=e=>{e.preventDefault();if(!entered)return;try{s=M.note(s,E.pose,$('note').value);persist();$('note').value='';notes();status();notice(saved?'Отметка сохранена локально.':'Отметка в памяти; сохранение не подтверждено.');}catch(e){notice(e.message);}};
$('export').onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(s,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='strata-legacy-notebook.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
function tick(now){
 if(playing&&now-lastSample>=100){lastSample=now;const p=E.pose;const next=M.observe(s,p);if(next!==s){s=next;persist();}
 $('position').textContent='X '+p.x.toFixed(0)+' / Z '+p.z.toFixed(0)+' м · '+s.cells.length+' клеток';
 if(lastPose){walkDistance+=Math.hypot(p.x-lastPose.x,p.z-lastPose.z);if(walkDistance>=1.35){walkDistance=0;if(sound){audio.step('concrete');if(s.settings.subtitles)$('sound-caption').textContent='[Шаги · ветер · условный дождь]';}}}lastPose=p;
 }requestAnimationFrame(tick);
}
apply();pause();requestAnimationFrame(tick);
