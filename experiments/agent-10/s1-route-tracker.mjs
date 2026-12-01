function createRouteTracker(plan,route){
 const ZERO="0".repeat(64),rooms=plan.rooms,edges=route.edges;
 let confirmed=ZERO,near=new Map();
 const inside=(p,b)=>p.every((v,i)=>v>=b.min[i]&&v<b.max[i]);
 const distance=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
 function observe(feet,events,tick){
  const local=feet.map((v,i)=>v-plan.origin[i]);
  const matches=rooms.filter(b=>inside(local,b));
  // An ambiguous overlap is not proof of being in a particular room.
  const room=matches.length===1?matches[0].id:null;
  for(const ev of events){
   if(ev.kind===4)throw Error("A07 recovery invalidates continuous route");
   if(ev.kind===1||ev.kind===2)near.set(ev.portal,Number(ev.tick));
  }
  for(const [id,t] of near)if(tick-t>600)near.delete(id);
  const entry=edges[0];
  const outside=matches.length===0&&distance(local,entry.points[0])<=120;
  const current=room??(outside?ZERO:null);
  const crossings=[];
  if(current!==null&&current!==confirmed){
   const edge=edges.find(e=>((e.fromRoom===confirmed&&e.toRoom===current)||(e.toRoom===confirmed&&e.fromRoom===current))&&near.has(e.id));
   if(edge){crossings.push({portal:edge.id,direction:edge.fromRoom===confirmed?"in":"out"});near.delete(edge.id);}
   confirmed=current;
  }
  return {room,crossings};
 }
 return {observe};
}
export {createRouteTracker};
