import {createRegionClient} from './region-client.mjs';
import {decodeRegion,tileKey,span} from './region-cache.mjs';
const el=(tag,text)=>{const e=document.createElement(tag);if(text)e.textContent=text;return e;};
// Distinct source context: no current-world player marker, buildings or teleport.
export function installSuccessorMap(host){
 const original=[...host.children].map(node=>({node,hidden:node.hidden}));
 const control=el('button','Новый мир: природа');control.type='button';control.id='successor-map-open';
 const panel=el('div');panel.hidden=true;panel.id='successor-map-panel';
 const bar=el('div');bar.style.cssText='display:flex;flex-wrap:wrap;gap:6px;align-items:center';
 const explanation=el('p','Новый, отдельный кандидат мира. Рельеф и вода рассчитываются по координатам; цивилизация и 3D-исследование здесь пока не подключены. Русла — расчётные линии стока, не физические водные меши.');explanation.className='sub';
 const canvas=el('canvas');canvas.width=960;canvas.height=520;canvas.id='successor-map-canvas';canvas.tabIndex=0;canvas.setAttribute('aria-label','Потоковая природная карта нового кандидата');canvas.style.cssText='width:100%;height:auto;max-height:62dvh;object-fit:contain;touch-action:none;cursor:grab;background:#151c18';
 const status=el('p');status.id='successor-map-status';status.setAttribute('role','status');
 const ctx=canvas.getContext('2d');let cx=0,cz=0,scale=canvas.width/800000,level=0,client=null,tiles=new Map(),wanted=[],failures=new Map(),drag=null,paint=0;
 let lastStats=null;
 function button(text,fn){const b=el('button',text);b.type='button';b.onclick=fn;bar.append(b);return b;}
 const project=(x,z)=>[(x-cx)*scale+canvas.width/2,(z-cz)*scale+canvas.height/2];
 function imageFor(t){const c=el('canvas');c.width=c.height=40;const g=c.getContext('2d'),im=g.createImageData(40,40);for(let z=0;z<40;z++)for(let x=0;x<40;x++){
  const i=z*41+x,a=t.heights[i],b=t.heights[i+1],d=t.heights[i+41],h=(a+b+d+t.heights[i+42])/4;
  const v=Math.max(0,Math.min(1,(h+10000)/200000));const shade=Math.max(-36,Math.min(36,(a-b+a-d)/Math.max(1,100*4**level)));
  const contour=(Math.floor(a/5000)!==Math.floor(b/5000)||Math.floor(a/5000)!==Math.floor(d/5000))?-12:0;
  im.data.set([Math.max(0,Math.min(255,Math.round(51+v*153+shade+contour))),Math.max(0,Math.min(255,Math.round(75+v*123+shade+contour))),Math.max(0,Math.min(255,Math.round(61+v*120+shade+contour))),255],(z*40+x)*4);
 }g.putImageData(im,0,0);return c;}
 function render(){paint=0;if(panel.hidden)return;ctx.fillStyle='#151c18';ctx.fillRect(0,0,canvas.width,canvas.height);let lo=Infinity,hi=-Infinity,water=0,channels=0;
  for(const q of wanted){const key=tileKey(q.rx,q.rz,q.level),s=span(q.level),ox=q.rx*s,oz=q.rz*s,p=project(ox,oz),t=tiles.get(key);ctx.save();ctx.beginPath();ctx.rect(p[0],p[1],s*scale,s*scale);ctx.clip();
   if(t){ctx.imageSmoothingEnabled=false;ctx.drawImage(t.image,p[0],p[1],s*scale,s*scale);lo=Math.min(lo,t.min);hi=Math.max(hi,t.max);
    if(t.data.water){const w=t.data.water;water+=w.triangles.length;channels+=w.channel_edges.length;const vertices=w.vertices_rational_cm.map(v=>project(Number(v[0])/v[2],Number(v[1])/v[2]));ctx.fillStyle='#7399ad';ctx.beginPath();for(const f of w.triangles){ctx.moveTo(...vertices[f[0]]);ctx.lineTo(...vertices[f[1]]);ctx.lineTo(...vertices[f[2]]);ctx.closePath();}ctx.fill();ctx.strokeStyle='#8ab3c3';for(const e of w.channel_edges){ctx.beginPath();ctx.moveTo(...project(e[0],e[2]));ctx.lineTo(...project(e[3],e[5]));ctx.lineWidth=Math.max(.65,e[6]*scale);ctx.stroke();}}
   }else{ctx.fillStyle=failures.has(key)?'#633e37':'#202b27';ctx.fillRect(p[0],p[1],s*scale,s*scale);}
   ctx.restore();ctx.strokeStyle='#9aa79d66';ctx.lineWidth=1;ctx.strokeRect(p[0],p[1],s*scale,s*scale);
  }
  ctx.fillStyle='#f0f3ea';ctx.font='14px monospace';ctx.fillText('N ↑',14,22);const meters=Math.max(100,Math.round(100/scale/100/100)*100);ctx.fillRect(14,canvas.height-20,meters*100*scale,2);ctx.fillText(meters+' м',14,canvas.height-27);
  const range=Number.isFinite(lo)?` · высоты ${(lo/100).toFixed(0)}…${(hi/100).toFixed(0)} м`:'';
  status.textContent=`${span(level)/100000} км/регион · X ${(cx/100000).toFixed(2)} км, Z ${(cz/100000).toFixed(2)} км · загружено ${tiles.size}/${wanted.length}${range} · ${level===0?`${water} треуг. воды, ${channels} рёбер русел`:'гидрология на этом LOD не рассчитана'}${failures.size?' · ошибки/граница области: '+failures.size:''}${lastStats?' · кэш '+lastStats.tiles+'/'+lastStats.maxTiles:''}`;
 }
 function schedule(){if(!paint)paint=requestAnimationFrame(render);}
 function refresh(){if(!client)return;level=0;while(level<2&&canvas.width/scale>span(level)*3)level++;const s=span(level),xmin=Math.floor((cx-canvas.width/2/scale)/s),xmax=Math.floor((cx+canvas.width/2/scale)/s),zmin=Math.floor((cz-canvas.height/2/scale)/s),zmax=Math.floor((cz+canvas.height/2/scale)/s);wanted=[];for(let rz=zmin;rz<=zmax;rz++)for(let rx=xmin;rx<=xmax;rx++)wanted.push({rx,rz,level});wanted.sort((a,b)=>Math.hypot((a.rx+.5)*s-cx,(a.rz+.5)*s-cz)-Math.hypot((b.rx+.5)*s-cx,(b.rz+.5)*s-cz)||a.rx-b.rx||a.rz-b.rz);
  const keys=new Set(wanted.map(q=>tileKey(q.rx,q.rz,q.level)));for(const k of tiles.keys())if(!keys.has(k))tiles.delete(k);for(const k of failures.keys())if(!keys.has(k))failures.delete(k);client.update(wanted);schedule();
 }
 function zoom(factor){scale=Math.max(canvas.width/(span(2)*2.8),Math.min(canvas.width/200000,scale*factor));refresh();}
 function close(){for(const {node,hidden} of original)node.hidden=hidden;client?.close();client=null;tiles.clear();failures.clear();lastStats=null;panel.hidden=true;control.textContent='Новый мир: природа';if(paint)cancelAnimationFrame(paint);paint=0;}
 function open(){for(const {node} of original)node.hidden=true;panel.hidden=false;control.textContent='Закрыть карту нового мира';const worker=new Worker(new URL('./region-worker.mjs',import.meta.url),{type:'module'});client=createRegionClient(worker,{onRegion(t,stats){try{const data=decodeRegion(t);tiles.set(t.key,{data,image:imageFor(data),min:Math.min(...data.heights),max:Math.max(...data.heights)});lastStats=stats;schedule();}catch(e){failures.set(t.key,String(e));schedule();}},onError(q,e){if(q)failures.set(q.key,e);else status.textContent='Ошибка генератора: '+e;schedule();}});zoom(1);}
 control.onclick=()=>{if(client)close();else open();};button('−',()=>zoom(.67));button('+',()=>zoom(1.5));button('К началу координат',()=>{cx=cz=0;refresh();});
 const input=el('input');input.type='text';input.placeholder='X, Z в км';input.setAttribute('aria-label','Координаты нового мира в километрах');input.style.width='160px';bar.append(input);button('Перейти на карте',()=>{const p=input.value.split(/[;,\s]+/).filter(Boolean).map(Number);if(p.length===2&&p.every(v=>Number.isFinite(v)&&Math.abs(v)<=100000)){cx=Math.round(p[0]*100000);cz=Math.round(p[1]*100000);refresh();}});
 canvas.addEventListener('wheel',e=>{e.preventDefault();zoom(e.deltaY<0?1.25:.8);},{passive:false});canvas.addEventListener('pointerdown',e=>{drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId);});canvas.addEventListener('pointermove',e=>{if(!drag)return;const ratio=canvas.width/canvas.getBoundingClientRect().width;cx-=(e.clientX-drag[0])*ratio/scale;cz-=(e.clientY-drag[1])*ratio/scale;drag=[e.clientX,e.clientY];refresh();});for(const type of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(type,()=>{drag=null;});
 canvas.addEventListener('keydown',e=>{const d=80/scale;if(e.key==='ArrowLeft')cx-=d;else if(e.key==='ArrowRight')cx+=d;else if(e.key==='ArrowUp')cz-=d;else if(e.key==='ArrowDown')cz+=d;else if(e.key==='+'||e.key==='=')zoom(1.5);else if(e.key==='-')zoom(.67);else return;e.preventDefault();refresh();});
 panel.append(explanation,bar,canvas,status);host.prepend(control);host.append(panel);
 const tab=host.closest('#tab-atlas'),dialog=host.closest('dialog');const observer=new MutationObserver(()=>{if(client&&(tab?.hidden||!dialog?.open))close();});if(tab)observer.observe(tab,{attributes:true,attributeFilter:['hidden']});if(dialog)observer.observe(dialog,{attributes:true,attributeFilter:['open']});
}
