// Integration regression, not a generator. All DTOs come from frozen 004.
import {createScenePhysics, packDistrict, packScene, walkRoute} from "./scene.mjs";
const WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b";
const PLAN="5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1";
const json=v=>JSON.stringify(v,(_,x)=>typeof x==="bigint"?x.toString():x);
const need=(value,msg)=>{if(!value)throw Error(msg);};
const key=t=>t.chunk.map(x=>BigInt(x).toString()).join(",");

export function windowForX(x) {
    return x<29500?0:x<30500?1:x<39500?2:x<40500?3:4;
}

export function actualWindow(scene,gpu,index,revision) {
    const chunks=[[2],[2,3],[3],[3,4,5],[4,5]][index];
    const tiles=scene.tiles.filter(t=>chunks.includes(Number(t.chunk[0])));
    need(tiles.length===chunks.length,"missing actual tile");
    const plans=index>=3?[{plan:scene.plan,colliders:scene.colliders}]:[];
    const window={worldId:scene.worldId,origin:scene.origin,horizontalLimit:scene.horizontalLimit,
        verticalLimit:scene.verticalLimit,spawn:scene.spawn,finalEpoch:scene.finalEpoch,revision,plans,tiles};
    // This is a subset of a previously VERIFIED 004 GPU receipt, not a new
    // renderer stream audit. Production A10 must pass its live audit catalog.
    const catalog={worldId:gpu.worldId,planHashes:plans.length?[gpu.planHash]:[],
        tileHashes:Object.fromEntries(tiles.map(t=>[key(t),gpu.tileHashes[key(t)]]))};
    return {window,catalog};
}

export async function runActualRegression(scene,gpu,route,source) {
    need(scene.worldId===WORLD&&gpu.worldId===WORLD&&scene.plan.sourceHash===PLAN&&gpu.planHash===PLAN,
        "not actual 004");
    need(scene.tiles.length===4&&route.length===544&&scene.colliders.length===1196,"frozen inputs differ");
    const v1=await createScenePhysics(source);
    v1.load(scene,gpu);
    const legacy=walkRoute(v1,scene.origin,route);
    need(legacy.ok,"AS07 v1 route: "+legacy.reason);
    const v2=await createScenePhysics(source);
    let revision=1,index=windowForX(Number(scene.spawn[0]));
    let input=actualWindow(scene,gpu,index,revision);
    v2.loadDistrict(input.window,input.catalog);
    const packets=[{tick:"0",revision,index,bytes:[...packDistrict(input.window,input.catalog)]}];
    const transitions=[];
    function replace(next) {
        const before=v2.snapshot();
        input=actualWindow(scene,gpu,next,++revision);
        v2.replaceDistrict(input.window,input.catalog);
        const after=v2.snapshot();
        need(json(before)===json(after),"stream replacement changed physical state");
        need(v2.streamStatus().revision===revision&&!v2.streamStatus().blocked,"replacement status");
        index=next;
        transitions.push({tick:String(before.tick),revision,index,feet:before.pose.feet.map(String)});
        packets.push({tick:String(before.tick),revision,index,bytes:[...packDistrict(input.window,input.catalog)]});
    }
    const driver={
        snapshot:v2.snapshot,events:v2.events,
        advance(ns,control) {
            const x=Number(v2.snapshot().pose.feet[0]);
            const next=windowForX(x);
            if(next!==index)replace(next);
            const after=v2.advance(ns,control);
            need(!v2.streamStatus().blocked,"unexpected stream stall");
            return after;
        }
    };
    const streamed=walkRoute(driver,scene.origin,route);
    need(streamed.ok,"AS07 v2 streamed route: "+streamed.reason);
    need(streamed.csv===legacy.csv,"004 streaming changed approved physics trace");
    need(transitions.length>=8&&index===0,"did not load and retire actual tiles/building");
    need(streamed.last.recoveries===0n&&streamed.last.droppedEvents===0n,"discontinuity");
    // A stale revision and bad GPU catalog must leave the current state intact.
    const before=json(v2.snapshot());
    for(const bad of [
        ()=>v2.replaceDistrict(input.window,input.catalog),
        ()=>v2.replaceDistrict({...input.window,revision:revision+1},
            {...input.catalog,planHashes:[PLAN]}),
    ]) {
        let rejected=false;try{bad();}catch{rejected=true;}
        need(rejected&&json(v2.snapshot())===before&&v2.streamStatus().revision===revision,"failed transaction");
    }
    return {csv:streamed.csv,legacyPacket:[...packScene(scene,gpu)],packets,
        result:{worldId:WORLD,planHash:PLAN,tiles:gpu.tileHashes,routePoints:streamed.reached,
            ticks:String(streamed.last.tick),recoveries:String(streamed.last.recoveries),
            droppedEvents:String(streamed.last.droppedEvents),transitions,
            catalogEvidence:"004 prior GPU receipt subset; live district GPU audit pending"}};
}

// Small ABI unit test only. Does not stand for actual city generation.
export async function runUnitStreaming(source) {
    const id=n=>n.toString(16).padStart(2,"0").repeat(32);
    const plan=(x,n)=>{
        const origin=[x,0,0],min=[0,0,4000],max=[1,300,4500];
        return {plan:{worldId:id(1),sourceHash:id(n),origin,
            components:[{id:id(n+1),material:1,min,max}],portals:[]},
            colliders:[{id:id(n+2),component:id(n+1),sourceHash:id(n),origin,shape:0,min,max,vertices:[]}]};
    };
    const tile=(x,n,layer)=>({worldId:id(1),sourceHash:id(n),chunk:[x,0],origin:[x*10000,0,0],
        epoch:6,layer,stepCm:1000,material:3,heights:Array(121).fill(0)});
    const first={worldId:id(1),origin:[0,0,0],horizontalLimit:1000000,verticalLimit:10000,
        spawn:[9800,0,4200],finalEpoch:6,revision:1,plans:[plan(5000,10)],tiles:[tile(0,2,1)]};
    const second={...first,revision:2,plans:[...first.plans,plan(10300,20)],tiles:[...first.tiles,tile(1,3,0)]};
    const cat=s=>({worldId:s.worldId,planHashes:s.plans.map(x=>x.plan.sourceHash),
        tileHashes:Object.fromEntries(s.tiles.map(t=>[key(t),t.sourceHash]))});
    const sim=await createScenePhysics(source);
    sim.loadDistrict(first,cat(first));
    const forward={x:1,sprint:true,focused:true};
    for(let i=0;i<100;i++)sim.advance(16666667,forward);
    need(sim.streamStatus().blocked&&sim.snapshot().feet[0]<=99,"walked beyond loaded coverage");
    const frozen=json(sim.snapshot());
    sim.replaceDistrict(second,cat(second));
    need(json(sim.snapshot())===frozen,"stream reset physics");
    for(let i=0;i<100;i++)sim.advance(16666667,forward);
    const at=sim.snapshot();
    need(at.feet[0]>100&&at.feet[0]<=102.7&&at.grounded&&at.recoveries===0n,"second plan wall missed");
    const third={...second,revision:3,plans:[second.plans[1]],tiles:[second.tiles[1]]};
    sim.replaceDistrict(third,cat(third));
    need(json(sim.snapshot())===json(at),"retirement reset physics");
    // Same second plan must retain its wall. Current tile/plan cannot vanish.
    for(const bad of [{...third,revision:4,plans:[]},{...third,revision:4,tiles:[first.tiles[0]],plans:[]}]) {
        let rejected=false;try{sim.replaceDistrict(bad,cat(bad));}catch{rejected=true;}
        need(rejected&&json(sim.snapshot())===json(at),"unsafe replacement accepted");
    }
    // Both independent plan origins collide in the same scene.
    const both={...second,revision:1,spawn:[4800,0,4200]};
    sim.loadDistrict(both,cat(both));
    for(let i=0;i<100;i++)sim.advance(16666667,forward);
    need(sim.snapshot().feet[0]<=49.7&&sim.snapshot().feet[0]>49.6,"first plan wall missed");
    return {unitOnly:true,blockedBeforeLoad:true,twoIndependentPlans:true,retiredWithoutReset:true};
}
