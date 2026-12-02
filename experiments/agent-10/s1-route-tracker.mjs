function createRouteTracker(plan,route){
 const ZERO="0".repeat(64),rooms=plan.rooms,edges=route.edges;
 let confirmed=ZERO,near=new Map(),lastTick=-1;
 const inside=(p,b)=>p.every((v,i)=>v>=b.min[i]&&v<b.max[i]);
 const distance=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
 function observe(feet,events,tick){
  const local=feet.map((v,i)=>v-plan.origin[i]);
  const matches=rooms.filter(b=>inside(local,b));
  // An ambiguous overlap is not proof of being in a particular room.
  const room=matches.length===1?matches[0].id:null;
  // A07 enter/exit are proximity membership, not crossing. A long stair can
  // legitimately remain active longer than the old 600-tick timeout.
  if(lastTick>=0&&tick-lastTick>120)near.clear();
  lastTick=tick;
  for(const ev of events){
   if(ev.kind===4)throw Error("A07 recovery invalidates continuous route");
   if(ev.kind===1||ev.kind===2)near.set(ev.portal,{active:ev.kind===1,tick:Number(ev.tick)});
  }
  for(const [id,p] of near)if(!p.active&&tick-p.tick>120)near.delete(id);
  const entry=edges[0];
  const outside=matches.length===0&&distance(local,entry.points[0])<=120;
  const current=room??(outside?ZERO:null);
  const crossings=[];
  if(current!==null&&current!==confirmed){
   const edge=edges.find(e=>((e.fromRoom===confirmed&&e.toRoom===current)||(e.toRoom===confirmed&&e.fromRoom===current))&&near.has(e.id));
   if(edge){crossings.push({portal:edge.id,direction:edge.fromRoom===confirmed?"in":"out"});if(!near.get(edge.id).active)near.delete(edge.id);}
   confirmed=current;
  }
  return {room,crossings};
 }
 return {observe};
}
export {createRouteTracker};
