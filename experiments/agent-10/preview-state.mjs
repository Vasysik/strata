function previewModel(){
 const world="legacy:strata-5a17a202-v1";
 const storageKey="strata:a10:legacy3d:v1";
 const defaults={fov:72,pixel:2,volume:.35,contrast:false,reduced:false,subtitles:true,keys:["KeyW","KeyA","KeyS","KeyD"]};
 const maxCells=4096,maxNotes=128,maxRoute=1024,MAX=1000000;
 const finiteCoord=n=>Number.isFinite(n)&&Math.abs(n)<=MAX;
 const cell=(x,z)=>Math.floor(x/48)+","+Math.floor(z/48);
 const cellOK=k=>typeof k==="string"&&/^-?\d{1,5},-?\d{1,5}$/.test(k)&&k.split(",").every(v=>Math.abs(Number(v))<=20834)&&k===k.split(",").map(Number).join(",");
 const validPose=p=>p&&[p.x,p.y,p.z].every(finiteCoord);
 const validKeys=k=>Array.isArray(k)&&k.length===4&&new Set(k).size===4&&k.every(v=>typeof v==="string"&&/^(Key[A-Z]|Arrow(Up|Down|Left|Right))$/.test(v)&&v!=="KeyM"&&v!=="KeyN");
 const fresh=()=>({version:1,world,cells:[],route:[],notes:[],settings:{...defaults,keys:[...defaults.keys]}});
 function validate(s){
  if(!s||s.version!==1||s.world!==world||!Array.isArray(s.cells)||s.cells.length>maxCells||new Set(s.cells).size!==s.cells.length||!s.cells.every(cellOK)||!Array.isArray(s.route)||s.route.length>maxRoute||!s.route.every(k=>cellOK(k)&&s.cells.includes(k))||!Array.isArray(s.notes)||s.notes.length>maxNotes)throw Error("Invalid preview save");
  const ids=new Set();
  for(const n of s.notes){if(!n||!Number.isSafeInteger(n.id)||n.id<1||ids.has(n.id)||!validPose(n)||!s.cells.includes(cell(n.x,n.z))||typeof n.text!=="string"||!n.text.trim()||n.text.length>500)throw Error("Invalid note");ids.add(n.id);}
  const v=s.settings;
  if(!v||!Number.isFinite(v.fov)||v.fov<55||v.fov>100||![2,3,4].includes(v.pixel)||!Number.isFinite(v.volume)||v.volume<0||v.volume>1||!["contrast","reduced","subtitles"].every(k=>typeof v[k]==="boolean")||!validKeys(v.keys))throw Error("Invalid settings");
  return {version:1,world,cells:[...s.cells],route:[...s.route],notes:s.notes.map(({id,x,y,z,text})=>({id,x,y,z,text})),settings:{fov:v.fov,pixel:v.pixel,volume:v.volume,contrast:v.contrast,reduced:v.reduced,subtitles:v.subtitles,keys:[...v.keys]}};
 }
 function decode(raw){if(typeof raw!=="string"||raw.length>500000)throw Error("Invalid save size");return validate(JSON.parse(raw));}
 function observe(s,p){
  if(!validPose(p))throw Error("Invalid legacy pose");
  const k=cell(p.x,p.z);if(s.route.at(-1)===k)return s;
  if(!s.cells.includes(k)&&s.cells.length>=maxCells)return s;
  return {...s,cells:s.cells.includes(k)?s.cells:[...s.cells,k],route:[...s.route,k].slice(-maxRoute)};
 }
 function note(s,p,text){
  if(!validPose(p)||typeof text!=="string"||!text.trim()||text.length>500||s.notes.length>=maxNotes)throw Error("Invalid note or full notebook");
  s=observe(s,p);if(!s.cells.includes(cell(p.x,p.z)))throw Error("Atlas full");
  const id=Math.max(0,...s.notes.map(n=>n.id))+1;if(!Number.isSafeInteger(id))throw Error("Notebook ID overflow");
  return {...s,notes:[...s.notes,{id,x:p.x,y:p.y,z:p.z,text:text.trim()}]};
 }
 function archive(g){
  if(!g||g.schema!=="a04-fixture-v1"||!Number.isInteger(g.width)||!Number.isInteger(g.height)||g.width<1||g.height<1||g.width*g.height>65536||!Array.isArray(g.events)||g.events.length>65536||!Array.isArray(g.snapshots)||g.snapshots.length>100)throw Error("Unsupported A04 archive");
  const ids=new Map(),eras=new Map();
  for(const e of g.snapshots){if(!e||!Number.isInteger(e.era)||e.era<0||eras.has(e.era)||typeof e.name!=="string"||e.name.length>200)throw Error("Invalid era");eras.set(e.era,e.name);}
  for(const e of g.events){if(!e||!Number.isSafeInteger(e.id)||ids.has(e.id)||!eras.has(e.era)||!Number.isInteger(e.town)||e.town<0||!Array.isArray(e.footprint)||e.footprint.length<1||e.footprint.length>65536||!e.footprint.every(p=>Number.isInteger(p)&&p>=0&&p<g.width*g.height)||!["cause","typology"].every(k=>typeof e[k]==="string"&&e[k].length<=200)||!(e.predecessor===null||Number.isSafeInteger(e.predecessor)))throw Error("Invalid A04 event");ids.set(e.id,e);}
  for(const e of ids.values())if(e.predecessor!==null&&(!ids.has(e.predecessor)||ids.get(e.predecessor).era>=e.era))throw Error("Invalid history lineage");
  return [...ids.values()].sort((a,b)=>a.era-b.era||a.id-b.id).map(e=>({id:e.id,era:eras.get(e.era),town:e.town,cause:e.cause,typology:e.typology,predecessor:e.predecessor}));
 }
 return {world,storageKey,fresh,validate,decode,observe,note,archive,cell,validKeys};
}
export const preview=previewModel();
