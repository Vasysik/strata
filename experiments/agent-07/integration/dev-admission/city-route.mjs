import {openDevelopmentPhysics,openDevelopmentAdmission,packDevelopmentRequest} from "../../web/development-physics.mjs";
const json=v=>JSON.stringify(v,(_,x)=>typeof x==='bigint'?x.toString():x),need=(ok,msg)=>{if(!ok)throw Error(msg);};
const center=p=>[0,2].map(i=>Math.floor(Number(p[i])/10000)),key=c=>c.join(',');
export async function runCity(read,write){
const text=async p=>new TextDecoder().decode(await read(p));
const route=JSON.parse(await text('input/route.json'));
const identity={canonicalWorld:false,contextId:route.contextId,sourceWorld:route.sourceWorld,context:await read('input/context.bin')};
const admissionWasm=await read('runtime/strata_a07_dev_admission.wasm'),physicsWasm=await read('runtime/strata_a07_controller.wasm');
const sim=await openDevelopmentPhysics({admissionWasm,physicsWasm,...identity}),projector=await openDevelopmentAdmission(admissionWasm);
const plans=new Map(),tiles=new Map();
for(const [pid,p] of Object.entries(route.plans)){
 const dir='geometry/'+p.dir,pack=await read(dir+'/colliders.pack'),tsv=(await text(dir+'/colliders.tsv')).trim().split('\n').slice(1);let off=0;
 const colliders=tsv.map(l=>{const [,,hash,n0]=l.split('\t'),n=Number(n0),bytes=Uint8Array.from(pack.subarray(off,off+n));off+=n;return {hash,bytes};});need(off===pack.length&&colliders.length===p.components,'closure');
 plans.set(pid,{hash:p.hash,bytes:await read(dir+'/plan.dev'),colliders});
}
async function window(c,revision){
 const needed=new Set();for(let x=c[0]-2;x<=c[0]+2;x++)for(let z=c[1]-2;z<=c[1]+2;z++)needed.add(key([x,z]));
 const owners=new Set();let changed=true;while(changed){changed=false;for(const k of needed)for(const p of route.chunks[k]??[]){if(owners.has(p))continue;owners.add(p);for(const v of route.plans[p].chunks)if(!needed.has(key(v))){needed.add(key(v));changed=true;}}}
 need(needed.size<=64,'tile budget');const tt=[];for(const k of [...needed].sort()){const v=route.tiles[k];need(v,'missing actual tile '+k);if(!tiles.has(k))tiles.set(k,{hash:v.hash,chunk:k.split(',').map(Number),bytes:await read('input/'+v.file)});tt.push(tiles.get(k));}
 return {revision,origin:route.origin,spawn:route.spawn,plans:[...owners].sort().map(p=>plans.get(p)),tiles:tt};
}
const cat=w=>({canonicalWorld:false,contextId:route.contextId,sourceWorld:route.sourceWorld,planHashes:w.plans.map(p=>p.hash),tileHashes:Object.fromEntries(w.tiles.map(t=>[key(t.chunk),t.hash]))});
const covered=new Set();for(const k of Object.keys(route.chunks)){const w=await window(k.split(',').map(Number),1);projector.project(packDevelopmentRequest(identity,w,cat(w)));for(const p of w.plans)covered.add(p.hash);}need(covered.size===63,'not all source plans admitted');
let revision=0,current=null,reached=0;const switches=[],schedule=[],events=[],rows=['phase,point,tick,x,y,z,eye,grounded,material,recoveries,global_x,global_y,global_z'];
async function publish(c,first=false){const w=await window(c,++revision),catalog=cat(w),raw=packDevelopmentRequest(identity,w,catalog),tick=first?0n:sim.snapshot().tick;const file='window-'+revision+'.dva';await write(file,raw);if(first){await write('initial.ad07',projector.project(raw));sim.loadDistrict(w,catalog);}else{const before=json(sim.snapshot());sim.prepareDistrict(w,catalog);need(json(sim.snapshot())===before,'prepare moved pose');sim.validateDistrict(revision);sim.commitDistrict(revision);need(json(sim.snapshot())===before,'commit moved pose');}current=key(c);schedule.push([String(tick),file].join('\t'));switches.push({tick:String(tick),revision,center:c,plans:w.plans.length,tiles:w.tiles.length});}
await publish(center(route.spawn),true);
const before=json(sim.snapshot()),w=await window(center(route.spawn),2),catalog=cat(w);
const modify=(p,i,v)=>({...p,colliders:p.colliders.map((c,j)=>i===j?v:c)});
const flip=b=>{const v=Uint8Array.from(b);v[100]^=1;return v;};
const p=w.plans[0],other=w.plans[1],replace=p=>({...w,plans:[p,...w.plans.slice(1)]});
const bad=[
 ['stale',()=>sim.prepareDistrict({...w,revision:1},catalog)],
 ['context',()=>sim.prepareDistrict(w,{...catalog,contextId:route.sourceWorld})],
 ['source-world',()=>sim.prepareDistrict(w,{...catalog,sourceWorld:route.contextId})],
 ['missing-plan',()=>sim.prepareDistrict({...w,plans:w.plans.slice(1)},catalog)],
 ['missing-tile',()=>sim.prepareDistrict({...w,tiles:w.tiles.slice(1)},catalog)],
 ['tampered-tile',()=>sim.prepareDistrict({...w,tiles:[{...w.tiles[0],bytes:flip(w.tiles[0].bytes)},...w.tiles.slice(1)]},catalog)],
 ['duplicate-tile',()=>sim.prepareDistrict({...w,tiles:[w.tiles[0],...w.tiles.slice(0,-1)]},catalog)],
 ['tampered-plan',()=>sim.prepareDistrict(replace({...p,bytes:flip(p.bytes)}),catalog)],
 ['missing-collider',()=>sim.prepareDistrict(replace({...p,colliders:p.colliders.slice(1)}),catalog)],
 ['tampered-collider',()=>sim.prepareDistrict(replace(modify(p,0,{...p.colliders[0],bytes:flip(p.colliders[0].bytes)})),catalog)],
 ['foreign-collider',()=>sim.prepareDistrict(replace(modify(p,0,other.colliders[0])),catalog)],
 ['duplicate-collider',()=>sim.prepareDistrict(replace(modify(p,0,p.colliders[1])),catalog)],
 ['duplicate-plan',()=>sim.prepareDistrict({...w,plans:[p,...w.plans]},catalog)]
];
const negatives=[];
function reject(name,f){let rejected=false;try{f();}catch{rejected=true;}need(rejected&&json(sim.snapshot())===before&&sim.streamStatus().revision===1&&sim.streamStatus().preparedRevision===0,'negative '+name);negatives.push(name);}
for(const [name,f] of bad)reject(name,f);
sim.prepareDistrict(w,catalog);sim.abortDistrict(2);need(json(sim.snapshot())===before&&sim.streamStatus().preparedRevision===0,'abort');
reject('aborted-revision-replay',()=>sim.prepareDistrict(w,catalog));revision=2;
const nature=await window([-38,2],1);need(nature.plans.length===0,'natural window occupied');
const t=nature.tiles.find(t=>key(t.chunk)==='-38,2');
const y=Number(new DataView(t.bytes.buffer,t.bytes.byteOffset,t.bytes.byteLength).getBigInt64(87+60*8,true));
nature.spawn=nature.origin=[-375000,y,25000];
const ns=await openDevelopmentPhysics({admissionWasm,physicsWasm,...identity});ns.loadDistrict(nature,cat(nature));
for(let i=0;i<120;i++)ns.advance(16666667,{focused:true,x:0,z:0});
need(ns.snapshot().grounded&&ns.snapshot().recoveries===0n,'natural support');
let failure=null;
try{for(let i=0;i<route.points.length;i++){const cp=route.points[i],goal=cp.feet.map((v,k)=>(v-route.origin[k])/100);let done=false;for(let j=0;j<1800;j++){const s=sim.snapshot(),dx=goal[0]-s.feet[0],dz=goal[2]-s.feet[2],dist=Math.hypot(dx,dz),dy=Math.abs(goal[1]-s.feet[1]);if(dist<0.08&&dy<0.34&&s.grounded){need(!cp.strict||dy<0.05,'strict floor point '+i);done=true;break;}const c=center(s.pose.feet);if(key(c)!==current)await publish(c);const scale=Math.max(dist,0.06);const a=sim.advance(16666667,{focused:true,x:dx/scale,z:dz/scale});need(a.pose&&a.tick===s.tick+1n&&a.recoveries===0n&&a.droppedEvents===0n&&!sim.streamStatus().blocked,'discontinuity');need(Math.hypot(a.feet[0]-s.feet[0],a.feet[2]-s.feet[2])<=0.20&&Math.abs(a.feet[1]-s.feet[1])<=0.40&&Math.abs(a.eye[1]-a.feet[1]-1.63)<1e-8,'motion/camera');events.push(...sim.events());rows.push([cp.phase,i,a.tick,...a.feet,a.eye[1],a.grounded,a.material,a.recoveries,...a.pose.feet].join(','));}need(done,'blocked '+i+' '+cp.phase+' '+json(sim.snapshot()));reached++;}}catch(e){failure=String(e);}
await write('route.csv',rows.join('\n')+'\n');await write('schedule.tsv',schedule.join('\n')+'\n');
const result={reached,total:route.points.length,ticks:String(sim.snapshot().tick),events,changes:switches,negativeProbes:negatives,aborted:true,naturalWindow:{plans:0,tiles:nature.tiles.length,ticks:String(ns.snapshot().tick),grounded:ns.snapshot().grounded},failure};
await write('result.json',json(result)+'\n');need(!failure,failure);need(route.targetPortalIds.every(id=>events.some(e=>e.portal===id)),'missing building entry events');return result;
}
