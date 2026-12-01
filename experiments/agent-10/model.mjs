function createModel(){
 const world="a10-fixture-v1", maxNotes=128, maxBytes=200000;
 const sites=[{id:"river",x:2,y:2,name:"Старая переправа",material:"gravel",events:[{id:"r1",year:1920,text:"Поселение возникло у переправы.",prev:null},{id:"r2",year:1958,text:"Переправа заменена промышленным мостом.",prev:"r1"}]},{id:"factory",x:10,y:2,name:"Цех № 4",material:"metal",events:[{id:"f1",year:1958,text:"Железнодорожная ветка позволила открыть цех.",prev:"r2"},{id:"f2",year:1994,text:"После остановки перевозок цех закрыли.",prev:"f1"}]},{id:"estate",x:10,y:8,name:"Рабочий квартал",material:"concrete",events:[{id:"e1",year:1971,text:"Построен для рабочих цеха.",prev:"f1"},{id:"e2",year:2003,text:"Дома опустели после закрытия предприятия.",prev:"f2"}]}];
 const defaults={volume:0.35,contrast:false,reduced:false,subtitles:true,keys:["KeyW","KeyA","KeyS","KeyD"]};
 const fresh=()=>({version:1,world,x:0,y:2,found:[],notes:[],settings:{...defaults,keys:[...defaults.keys]}});
 const validPos=(x,y)=>Number.isInteger(x)&&Number.isInteger(y)&&x>=0&&x<=14&&y>=0&&y<=10;
 const walkable=(x,y)=>validPos(x,y)&&((y===2&&x<=10)||(x===10&&y>=2&&y<=8)||(y===8&&x>=10));
 const siteAt=(x,y)=>sites.find(s=>s.x===x&&s.y===y);
 const validKeys=k=>Array.isArray(k)&&k.length===4&&new Set(k).size===4&&k.every(v=>typeof v==="string"&&/^(Key[A-Z]|Arrow(Up|Down|Left|Right))$/.test(v));
 function validate(s){
  if(!s||s.version!==1||s.world!==world||!walkable(s.x,s.y)||!Array.isArray(s.found)||s.found.length>sites.length||new Set(s.found).size!==s.found.length||!s.found.every(id=>sites.some(v=>v.id===id))||!Array.isArray(s.notes)||s.notes.length>maxNotes)throw Error("Invalid save");
  const ids=new Set();
  for(const n of s.notes){if(!n||!Number.isInteger(n.id)||n.id<1||ids.has(n.id)||!walkable(n.x,n.y)||typeof n.text!=="string"||!n.text.trim()||n.text.length>500||typeof n.share!=="boolean")throw Error("Invalid note");ids.add(n.id);}
  const v=s.settings;
  if(!v||!Number.isFinite(v.volume)||v.volume<0||v.volume>1||!["contrast","reduced","subtitles"].every(k=>typeof v[k]==="boolean")||!validKeys(v.keys))throw Error("Invalid settings");
  return {version:1,world,x:s.x,y:s.y,found:[...s.found],notes:s.notes.map(({id,x,y,text,share})=>({id,x,y,text,share})),settings:{volume:v.volume,contrast:v.contrast,reduced:v.reduced,subtitles:v.subtitles,keys:[...v.keys]}};
 }
 function decode(raw){if(typeof raw!=="string"||raw.length>maxBytes)throw Error("Invalid save size");return validate(JSON.parse(raw));}
 function move(s,dx,dy){if(!Number.isInteger(dx)||!Number.isInteger(dy)||Math.abs(dx)+Math.abs(dy)!==1)throw Error("Invalid step");const x=s.x+dx,y=s.y+dy;if(!walkable(x,y))return s;const site=siteAt(x,y);return {...s,x,y,found:site&&!s.found.includes(site.id)?[...s.found,site.id]:s.found};}
 function addNote(s,text,share=false){if(typeof text!=="string"||typeof share!=="boolean"||!text.trim()||text.length>500||s.notes.length>=maxNotes)throw Error("Invalid note or full notebook");return {...s,notes:[...s.notes,{id:Math.max(0,...s.notes.map(n=>n.id))+1,x:s.x,y:s.y,text:text.trim(),share}]};}
 function status(s){return {connection:"offline",outbox:s.notes.filter(n=>n.share).length,replicated:0};}
 function material(x,y){return x===10&&y>2&&y<8?"metal":y===8?"concrete":"gravel";}
 return {world,sites,fresh,validate,decode,move,addNote,status,walkable,siteAt,validKeys,material};
}
export const model = createModel();
