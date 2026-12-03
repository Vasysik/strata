// Original offline score; starts only after explicit play gesture.
let track,enabled=true,started=false,volume=.28,button,status;
function sync(){
 if(!track)return;
 track.volume=volume;
 if(button){button.textContent=enabled?'Музыка: вкл':'Музыка: выкл';button.setAttribute('aria-pressed',String(enabled));}
 if(started&&enabled&&!document.hidden)track.play().then(()=>{status.textContent='Саундтрек играет';}).catch(()=>{status.textContent='Нажмите «Музыка», чтобы запустить звук.';});
 else {track.pause();if(status)status.textContent=enabled?'Музыка ожидает входа в мир':'Музыка выключена';}
}
export function installReleaseMusic(){
 if(track)return;
 track=new Audio(new URL('./strata-score.wav',import.meta.url));track.loop=true;track.preload='none';
 const row=document.createElement('div');row.style.cssText='display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0';
 button=document.createElement('button');button.type='button';button.id='release-music';button.onclick=()=>{enabled=!enabled;started=true;sync();};
 const label=document.createElement('label');label.textContent='Музыка ';
 const slider=document.createElement('input');slider.id='release-music-volume';slider.type='range';slider.min='0';slider.max='1';slider.step='.01';slider.value=String(volume);slider.oninput=()=>{volume=Number(slider.value);if(track)track.volume=volume;};label.append(slider);
 status=document.createElement('small');status.id='release-music-status';status.setAttribute('role','status');
 row.append(button,label,status);document.getElementById('tab-settings').append(row);
 document.getElementById('play').addEventListener('click',()=>{started=true;sync();});
 document.addEventListener('visibilitychange',sync);
 window.addEventListener('pagehide',()=>track.pause());
 track.addEventListener('error',()=>{status.textContent='Не удалось загрузить локальную музыку';});
 sync();
}
