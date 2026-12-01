import {createRenderer} from "./renderer.js";
import {loadScene} from "./scene-loader.mjs";
import {cameraFromA07} from "./camera.mjs";
import {createScenePhysics,walkRoute} from "./physics/scene.mjs";
import {worldUvPhase,sha} from "./records.mjs";
const $=id=>document.getElementById(id);
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const get=async p=>{const r=await fetch(p);if(!r.ok)throw Error(p);return r;};
const json=async p=>(await get(p)).json();
const sorted=o=>JSON.stringify(Object.entries(o).sort(([a],[b])=>a.localeCompare(b)));
const stable=o=>JSON.stringify(o,(_,v)=>typeof v==="bigint"?String(v):v);
const batchKey=b=>JSON.stringify([b.kind,b.sourceHash,b.origin,b.count,b.sha256,sorted(b.materials)]);
const waitFrame=()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
try{
 const [{scene,meta,camera},physics,route,independent,knownTrace]=await Promise.all([
 loadScene("./scene.json"),json("./physics/physics-scene.json"),json("./physics/route.json"),
 json("./independent-batches.json"),(await get("./physics/approved-route.csv")).text()]);
 need(scene.worldId===physics.worldId,"world mismatch");
 const sim=await createScenePhysics(new Uint8Array(await (await get("./physics/strata_a07_controller.wasm")).arrayBuffer()));
 const engine=await createRenderer($("view"),{wasmUrl:"./strata_a02.wasm",scene,camera,backend:"webgl",onStatus:s=>$("status").textContent=s});
 engine.setQuality(640);
 const audit=await engine.auditGpu();
 need(audit.backend==="WebGL2"&&audit.worldId===physics.worldId,"GPU backend/world");
 need(audit.batches.map(batchKey).sort().join("\n")===independent.batches.map(batchKey).sort().join("\n"),"GPU vs independent A05 stream bytes/materials");
 need(audit.meshBytes===independent.meshBytes&&audit.batches.length===6,"complete geometry");
 need(audit.albedoSha256===meta.atlas.albedoSha256&&audit.roughnessSha256===meta.atlas.roughnessSha256,"actual texture readback");
 need(audit.sourceCatalog.planHash===physics.plan.sourceHash&&sorted(audit.sourceCatalog.tileHashes)===sorted(Object.fromEntries(physics.tiles.map(t=>[t.chunk.join(","),t.sourceHash]))),"actual GPU vs physics catalog");
 const initial=sim.load(physics,audit.sourceCatalog);
 const snapshots=new Map();
 const remember=s=>{snapshots.set(String(s.tick),structuredClone(s));return s;};
 const traced={snapshot:()=>remember(sim.snapshot()),advance:(...args)=>remember(sim.advance(...args)),events:()=>sim.events()};
 const result=walkRoute(traced,physics.origin,route);
 need(result.ok&&result.reached===544&&result.last.tick===9328n&&result.last.recoveries===0n&&result.last.droppedEvents===0n,"actual continuous controller route");
 need(result.csv===knownTrace,"actual browser trace differs from approved runtime trace");
 const [header,...lines]=result.csv.trim().split("\n");
 const keys=header.split(",");const rows=lines.map(l=>Object.fromEntries(keys.map((k,i)=>[k,l.split(",")[i]])));
 const view=(name,row,yaw,pitch)=>{const s=snapshots.get(row.tick);need(s&&s.grounded,"missing grounded actual A07 sample");return {name,phase:row.phase,tick:row.tick,camera:cameraFromA07(physics.worldId,physics.origin,s,yaw,pitch),eye:s.eye,feet:s.feet};};
 const pick=(phase,score)=>rows.filter(r=>r.phase===phase&&r.grounded==="true").sort((a,b)=>score(a)-score(b))[0];
 const facade=pick("street",r=>Math.abs(Number(r.eye_x)+35));
 const entry=pick("entry",r=>Math.abs(Number(r.eye_x)+1.2));
 const stairs=pick("stairs",r=>Math.abs(Number(r.tick)-4328));
 const apartment=pick("apartment",r=>Math.abs(Number(r.tick)-4565));
 const window=pick("apartment",r=>Math.abs(Number(r.tick)-4593));
 const aim=r=>{const dx=Number(r.target_x)-Number(r.x_m),dz=Number(r.target_z)-Number(r.z_m);return ((Math.round(Math.atan2(dx,-dz)*18000/Math.PI)+18000)%36000+36000)%36000-18000;};
 const views=[view("facade",facade,9000,1200),view("entry",entry,9000,0),view("stairs",stairs,aim(stairs),1000),view("apartment",apartment,aim(apartment),0),view("window-candidate",window,-12000,0)];
 const capture=async name=>{const v=views.find(v=>v.name===name);need(v,"unknown view");engine.setCamera(v.camera);await waitFrame();await waitFrame();const state=engine.getStats();need(state.ready&&state.frames>0&&!state.error&&state.triangles>0,"render failure");need(state.camera.join(",")===v.camera.eyeCm.map(String).join(","),"camera mismatch");$("info").textContent=stable({view:v,backend:state.backend,adapter:state.adapter,triangles:state.triangles});return JSON.parse(stable({view:v,state}));};
 for(const v of views){const button=document.createElement("button");button.textContent=v.name;button.onclick=()=>capture(v.name);$("views").append(button);}
 // The same exact GPU-bound geometry, atlas, and actual controller-derived eye
 // are used for each inspection; yaw/pitch are review look directions only.
 globalThis.STRATA_004={engine,audit,views,capture,routeCsv:result.csv,route:JSON.parse(stable({ok:result.ok,reached:result.reached,last:result.last})),worldId:scene.worldId};
 await capture("facade");document.documentElement.dataset.reviewReady="true";
}catch(e){$("status").textContent=String(e);document.documentElement.dataset.reviewReady="error";throw e;}