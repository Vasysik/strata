import {model as M} from './model.mjs';
import {Ambience} from './audio.mjs';
const $=id=>document.getElementById(id), storageKey='strata:a10:fixture:v1', audio=new Ambience();
const dirs=[[0,-1],[-1,0],[0,1],[1,0]];
let s=M.fresh(), entered=false, paused=false, sound=false, saved=false, blocked=false;
const notice=t=>{$('notice').textContent=t;};
try{const raw=localStorage.getItem(storageKey);if(raw!==null){s=M.decode(raw);saved=true;}}
catch{blocked=true;notice('Сохранение недоступно или повреждено. Исходные данные не перезаписываются. Экспортируйте текущую сессию вручную.');}
function persist(){
 saved=false;if(blocked)return;
 try{localStorage.setItem(storageKey,JSON.stringify(M.validate(s)));saved=true;}
 catch{notice('Не удалось записать локальные данные. Экспортируйте журнал.');}
}
function li(list,t){const item=document.createElement('li');item.textContent=t;list.append(item);}
function render(){
 const st=M.status(s);$('status').textContent='Соединение: offline · локально: '+(saved?'сохранено':'не подтверждено')+' · pending: '+st.outbox+' · replicated: 0 (сетевого адаптера нет)';
 $('position').textContent='Координаты '+s.x+', '+s.y+' · открыто мест '+s.found.length+'/'+M.sites.length;
 $('map').replaceChildren();for(let y=0;y<=10;y++)for(let x=0;x<=14;x++){const cell=document.createElement('span'),site=M.siteAt(x,y);
 if(M.walkable(x,y))cell.classList.add('path');
 if(site&&s.found.includes(site.id)){cell.classList.add('visited');cell.textContent=site.name[0];}
 if(s.notes.some(n=>n.x===x&&n.y===y))cell.classList.add('marker');
 if(s.x===x&&s.y===y){cell.classList.add('player');cell.textContent='@';}
 $('map').append(cell);}
 $('history').replaceChildren();for(const id of s.found){const site=M.sites.find(v=>v.id===id);li($('history'),site.name+': '+site.events.map(e=>e.year+' — '+e.text).join(' / '));}
 $('notes').replaceChildren();for(const n of s.notes)li($('notes'),'['+n.x+','+n.y+'] '+n.text+(n.share?' · pending (черновик)':' · только локально'));
 document.body.classList.toggle('high',s.settings.contrast);
 $('pause').disabled=!entered;$('sound').disabled=!entered;$('save-note').disabled=!entered||paused;
 for(const b of document.querySelectorAll('[data-dir]'))b.disabled=!entered||paused;
 audio.update(s,paused||!entered||!sound);
 if(!s.settings.subtitles)$('caption').textContent='';
}
function move(i){
 if(!entered||paused)return;
 const before=s,next=M.move(s,...dirs[i]);if(next===s){notice('Проход закрыт.');return;}
 s=next;persist();render();if(sound)audio.step(M.material(s.x,s.y));
 if(s.settings.subtitles)$('caption').textContent='[Шаги: '+({metal:'металл',gravel:'гравий',concrete:'бетон'})[M.material(s.x,s.y)]+']'+(Math.hypot(s.x-10,s.y-2)<3?' [низкий гул цеха]':' [ветер, дождь]');
 notice(s.found.length>before.found.length?'Обнаружено: '+M.siteAt(s.x,s.y).name:'');
}
function pause(){
 if(!entered||paused)return;paused=true;
 for(const k of ['volume','contrast','reduced','subtitles']){const el=$(k);if(k==='volume')el.value=s.settings[k];else el.checked=s.settings[k];}
 s.settings.keys.forEach((v,i)=>$('key'+i).value=v);$('setting-error').textContent='';$('settings').showModal();render();
}
function resume(){
 const keys=dirs.map((_,i)=>$('key'+i).value.trim());if(!M.validKeys(keys)){$('setting-error').textContent='Нужны четыре разных допустимых кода.';return;}
 s={...s,settings:{keys,volume:Number($('volume').value),contrast:$('contrast').checked,reduced:$('reduced').checked,subtitles:$('subtitles').checked}};
 persist();$('settings').close();paused=false;render();$('pause').focus();
}
$('enter').onclick=()=>{entered=true;$('enter').disabled=true;persist();render();$('pause').focus();};
$('pause').onclick=pause;$('resume').onclick=resume;$('settings').addEventListener('cancel',e=>{e.preventDefault();resume();});
$('sound').onclick=async()=>{if(sound){sound=false;$('sound').textContent='Включить звук';render();return;}
 try{await audio.start();sound=true;$('sound').textContent='Выключить звук';render();}catch(e){notice('Звук недоступен: '+e.message);}};
document.querySelectorAll('[data-dir]').forEach(b=>b.onclick=()=>move(Number(b.dataset.dir)));
document.addEventListener('keydown',e=>{if(e.code==='Escape'&&entered&&!paused){e.preventDefault();pause();return;}if(e.target instanceof HTMLElement&&['INPUT','TEXTAREA','SELECT','BUTTON'].includes(e.target.tagName)&&e.target.tagName!=='BUTTON')return;if(e.altKey||e.ctrlKey||e.metaKey||e.repeat)return;const i=s.settings.keys.indexOf(e.code);if(i>=0&&entered&&!paused){e.preventDefault();move(i);}});
window.addEventListener('blur',pause);document.addEventListener('visibilitychange',()=>{if(document.hidden)pause();});
$('note-form').onsubmit=e=>{e.preventDefault();if(!entered||paused)return;try{s=M.addNote(s,$('note').value,$('share').checked);persist();render();$('note').value='';$('share').checked=false;notice(saved?'Отметка сохранена локально.':'Отметка в памяти, локальная запись не подтверждена.');}catch(e){notice(e.message);}};
$('export').onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(s,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='strata-a10-fixture.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
render();
