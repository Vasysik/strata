// Shared diagnostic route runner (browser/Node); only original 60-Hz walk and stage operations.
export const sample=e=>Array.from({length:8},(_,i)=>e.rgw_sample(i));
const must=(v,s)=>{if(!v)throw Error(s)};
export async function makeWalk(wasm,packet,expected=0){
  const e=(await WebAssembly.instantiate(wasm,{})).instance.exports;
  const ptr=e.rgw_buffer(packet.length);must(ptr>0,"buffer");new Uint8Array(e.memory.buffer,ptr,packet.length).set(packet);
  must(e.rgw_open()===expected,"open code "+expected);return e;
}
export function runRoute(e,ad){
  const a=ad.axis,ai=a===0?0:2,span=ad.half*100,o=sample(e),tape=[],traj=[];
  const height=(p)=>{
    const l=p[ai],across=p[ai===0?2:0];
    const j=Math.floor((l+span)/100),h=ad.cells[j];must(h,"outside oracle");
    const lFrac=(l+span-j*100)/100,t=across/100;
    const [u,v]=a===0?[lFrac,t]:[t,lFrac];const [, ,A,B,C,D]=h;
    return (u+v<=1?A*(1-u-v)+B*u+C*v:B*(1-v)+C*(1-u)+D*(u+v-1))/100;
  };
  const maxSlope=Math.max(...ad.cells.flatMap(([, , A,B,C,D])=>[(Math.abs(B-A)+Math.abs(C-A))/10000,(Math.abs(D-B)+Math.abs(D-C))/10000]));
  // Exact independent vertical support for this controller's conservative expanded
  // triangular halfspaces: intersect square-expanded footprint, top and AABB cap.
  // At shared edges a top plane can conservatively extend beyond its source triangle.
  const oracle=(p)=>{
    const R=.30,values=[];
    for(let j=0;j<ad.cells.length;j++){
      const n=(j-ad.half)*100;
      const x=p[0]-(a===0?n:0),z=p[2]-(a===1?n:0);
      if(x< -R||x>100+R||z< -R||z>100+R)continue;
      const [A,B,C,D]=ad.cells[j].slice(2).map(h=>h/100);
      if(x+z<=100+2*R){const gx=(B-A)/100,gz=(C-A)/100;values.push(Math.min(Math.max(A,B,C),A+gx*x+gz*z+R*(Math.abs(gx)+Math.abs(gz))))}
      if(x+z>=100-2*R){const gx=(D-C)/100,gz=(D-B)/100;values.push(Math.min(Math.max(B,C,D),D+gx*(x-100)+gz*(z-100)+R*(Math.abs(gx)+Math.abs(gz))))}
    }return Math.max(...values);
  };
  let maxOracleError=0;
  let old=o,ymin=old[1],ymax=old[1],step=0,verticalStep=0,dist=0,worst=0,cross=0,swaps=0,ticks=0;
  const sig=()=>{const p=sample(e);traj.push(...p);return p};
  const go=(op)=>{
    const ok=op>=4?e.rgw_switch(op-4):e.rgw_walk(op===0?1:op===1?-1:0,op===2?1:op===3?-1:0);
    must(ok===0,"operation "+op+" code "+ok+" / "+old);
    tape.push(op);const p=sig();
    if(op>=4){must(old.slice(0,7).every((v,i)=>Object.is(v,p[i])),"switch changed actor");swaps++}
    else{
      ticks++;must(p[3]===old[3]+1&&p[4]===0&&p[5]===1&&p[6]===1,"controller support");
      const d=Math.hypot(p[0]-old[0],p[2]-old[2]),dy=Math.abs(p[1]-old[1]);
      must(d<0.08&&dy<0.12,"discontinuous step "+[d,dy,old,p]);
      if((p[ai]<0)!==(old[ai]<0))cross++;
      step=Math.max(step,d);verticalStep=Math.max(verticalStep,dy);dist+=d;
      ymin=Math.min(ymin,p[1]);ymax=Math.max(ymax,p[1]);
      const err=Math.abs(p[1]-height(p));worst=Math.max(worst,err);
      // One radius to an overlap, one back across a neighboring plane and one for the support offset.
      must(err<3*.30*maxSlope+.001,"body beyond conservative plane-support bound "+err);
      const oe=Math.abs(oracle(p)-p[1]);maxOracleError=Math.max(maxOracleError,oe);must(oe<0.0004,"physical top differs from independent expanded-plane oracle "+oe);
    }
    old=p;
  };
  const drive=(direction,goal)=>{
    const code=(a===0?0:2)+(direction<0?1:0);
    while(direction*(goal-old[ai])>0){must(ticks<50000,"walk timeout");go(code)}
  };
  // No pose setter, air move, or resets are exposed by RGW1. Refuse illegal swaps atomically.
  must(e.rgw_switch(2)===7&&sample(e).every((v,i)=>v===old[i]),"bad swap moved body");
  must(e.rgw_open()===9&&sample(e).every((v,i)=>v===old[i]),"duplicate init changed body");
  drive(1,-span*.4);go(5);drive(1,span*.4);go(6);drive(1,span-10);
  drive(-1,span*.4);go(5);drive(-1,-span*.4);go(4);drive(-1,-span+10);
  must(cross===2&&swaps===4&&dist>2*(2*span-21),"short route");
  const out=new Uint8Array(traj.length*8);const dv=new DataView(out.buffer);traj.forEach((v,i)=>dv.setFloat64(i*8,v,true));
  return {tape:Uint8Array.from(tape),trajectory:out,summary:{ticks,swaps,crossings:cross,distanceMeters:dist,heightRangeM:[ymin,ymax],maxStepM:step,maxVerticalStepM:verticalStep,maxFootVsExactTriangleCenterM:worst,maxIndependentSupportErrorM:maxOracleError,conservativeCenterEnvelopeM:3*.30*maxSlope+.001,start:o,end:old}};
}
