import {readFile,writeFile,mkdir} from "node:fs/promises";
import {join} from "node:path";
import {openDevelopmentPhysics,openDevelopmentAdmission,packDevelopmentRequest} from "../../web/development-physics.mjs";

const [admissionPath,physicsPath,input,out]=process.argv.slice(2);
await mkdir(out,{recursive:true});
const admissionWasm=await readFile(admissionPath),physicsWasm=await readFile(physicsPath);
const route=JSON.parse(await readFile(join(input,"route.json"),"utf8"));
const identity={canonicalWorld:false,contextId:route.contextId,sourceWorld:route.sourceWorld,
    context:await readFile(join(input,"context.bin"))};
const sim=await openDevelopmentPhysics({admissionWasm,physicsWasm,...identity});
const projector=await openDevelopmentAdmission(admissionWasm);
const json=v=>JSON.stringify(v,(_,x)=>typeof x==="bigint"?x.toString():x);
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
const center=p=>[0,2].map(i=>Math.floor(Number(p[i])/10000));
const all=new Map();
for(const [k,v] of Object.entries(route.tiles))all.set(k,{hash:v.hash,chunk:k.split(",").map(Number),bytes:await readFile(join(input,v.file))});
let revision=0,current=null;
const changes=[],schedule=[],rows=["point,tick,x,y,z,eye,grounded,material,recoveries,global_x,global_y,global_z"];
let negatives=0;
function window(c,rev) {
    const tiles=[];
    for(let dz=-2;dz<=2;dz++)for(let dx=-2;dx<=2;dx++){
        const k=[c[0]+dx,c[1]+dz].join(",");need(all.has(k),"missing original tile "+k);tiles.push(all.get(k));
    }
    return {revision:rev,origin:route.origin,spawn:route.spawn,plans:[],tiles};
}
const catalog=w=>({canonicalWorld:false,contextId:route.contextId,sourceWorld:route.sourceWorld,
    planHashes:[],tileHashes:Object.fromEntries(w.tiles.map(t=>[t.chunk.join(","),t.hash]))});
async function publish(c,first=false) {
    const w=window(c,++revision),cat=catalog(w);
    const raw=packDevelopmentRequest(identity,w,cat),projected=projector.project(raw);
    const tick=first?0n:sim.snapshot().tick;
    const file="window-"+revision+".dva";
    await writeFile(join(out,file),raw);
    if(first){
        await writeFile(join(out,"initial.ad07"),projected);
        sim.loadDistrict(w,cat);
    }else{
        const before=json(sim.snapshot());
        sim.prepareDistrict(w,cat);
        need(json(sim.snapshot())===before,"staging moved player");
        sim.validateDistrict(revision);sim.commitDistrict(revision);
        need(json(sim.snapshot())===before,"commit changed pose");
        changes.push({tick:String(tick),revision,center:c});
    }
    schedule.push([String(tick),file].join("\t"));current=c.join(",");
}
await publish(center(route.spawn),true);
const before=json(sim.snapshot()),c0=center(route.spawn);
const w=window(c0,revision+1),cat=catalog(w);
const tampered=Uint8Array.from(w.tiles[0].bytes);tampered[100]^=1;
const bad=[
    ()=>sim.prepareDistrict({...w,revision},cat),
    ()=>sim.prepareDistrict(w,{...cat,contextId:route.sourceWorld}),
    ()=>sim.prepareDistrict(w,{...cat,sourceWorld:route.contextId}),
    ()=>sim.prepareDistrict(w,{...cat,planHashes:["1".repeat(64)]}),
    ()=>sim.prepareDistrict({...w,tiles:w.tiles.slice(1)},cat),
    ()=>sim.prepareDistrict({...w,tiles:[{...w.tiles[0],bytes:tampered},...w.tiles.slice(1)]},cat),
    ()=>sim.prepareDistrict({...w,tiles:[w.tiles[0],...w.tiles.slice(0,-1)]},cat),
    ()=>sim.prepareDistrict({...w,tiles:w.tiles.map((t,i)=>i===0?{...t,chunk:[t.chunk[0]+99,t.chunk[1]]}:t)},
        {...cat,tileHashes:{...Object.fromEntries(w.tiles.slice(1).map(t=>[t.chunk.join(","),t.hash])),
            [[w.tiles[0].chunk[0]+99,w.tiles[0].chunk[1]].join(",")]:w.tiles[0].hash}})
];
for(const f of bad){let rejected=false;try{f();}catch{rejected=true;}
    need(rejected&&json(sim.snapshot())===before&&sim.streamStatus().revision===1&&sim.streamStatus().preparedRevision===0,"negative case");negatives++;}
for(let i=0;i<route.points.length;i++){
    const goal=route.points[i].map((v,k)=>(v-route.origin[k])/100);
    let done=false;
    for(let j=0;j<1800;j++){
        const s=sim.snapshot(),dx=goal[0]-s.feet[0],dz=goal[2]-s.feet[2],dist=Math.hypot(dx,dz);
        if(dist<0.08&&Math.abs(goal[1]-s.feet[1])<0.10&&s.grounded){done=true;break;}
        const c=center(s.pose.feet);
        if(c.join(",")!==current)await publish(c);
        const scale=Math.max(dist,0.06);
        const a=sim.advance(16666667,{focused:true,x:dx/scale,z:dz/scale});
        need(a.pose&&a.tick===s.tick+1n&&a.recoveries===0n&&a.droppedEvents===0n&&!sim.streamStatus().blocked,
            "discontinuity or missing coverage");
        need(Math.hypot(a.feet[0]-s.feet[0],a.feet[2]-s.feet[2])<=0.20&&
            Math.abs(a.feet[1]-s.feet[1])<=0.40&&Math.abs(a.eye[1]-a.feet[1]-1.63)<1e-8,"motion/camera");
        need(sim.events().length===0,"road-only portal event");
        rows.push([i,a.tick,...a.feet,a.eye[1],a.grounded,a.material,a.recoveries,...a.pose.feet].join(","));
    }
    need(done,"actual road waypoint "+i);
}
need(changes.length>=2,"route did not cross chunks");
await writeFile(join(out,"route.csv"),rows.join("\n")+"\n");
await writeFile(join(out,"schedule.tsv"),schedule.join("\n")+"\n");
await writeFile(join(out,"result.json"),JSON.stringify({scope:route.scope,contextId:route.contextId,sourceWorld:route.sourceWorld,
    roads:route.roads,points:route.points.length,ticks:String(sim.snapshot().tick),recovery:"0",
    negativeProbes:negatives,changes},null,2)+"\n");
console.log(await readFile(join(out,"result.json"),"utf8"));
