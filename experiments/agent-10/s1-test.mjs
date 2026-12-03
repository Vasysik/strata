import {s1} from './s1-state.mjs';
function checks(M){
 const id=n=>n.toString(16).padStart(64,"0"),world=id(1),parcel=id(2),plan=id(3),history=id(4),building=id(5),tile=id(6),room=id(7);
 const scene={stage:"s1-offline",world,manifestVerified:true,planHash:plan,parcel,history,building,render:{world,planHash:plan,terrainHashes:[tile]},physics:{world,planHash:plan,terrainHashes:[tile]},materials:{world,planHash:plan,atlasHash:id(8)},route:{entryPortal:id(9),stairPortal:id(10),roomPortal:id(11),room,spawnFeet:[0,0,0]}};
 const event={id:history,subject:parcel,parcel,anchor:[0,0,0],epoch:6,stage:7,kind:9,cause:5,predecessors:[]};
 const graph={schema:"a04-s1-v2",world,events:[event],epochs:[{epoch:6,name:"decline",year:155,parcels:[{id:parcel,history,c1_typology:1,entrance:[0,0,0]}]}]};
 let count=0;const ok=v=>{if(!v)throw Error("assertion "+count);count++};const bad=f=>{let b=false;try{f()}catch{b=true}ok(b)};
 const b=M.bind(scene,graph);ok(b.history.length===1);bad(()=>M.bind({...scene,manifestVerified:false},graph));bad(()=>M.bind(scene,{...graph,world:id(99)}));bad(()=>M.bind({...scene,physics:{...scene.physics,terrainHashes:[id(99)]}},graph));bad(()=>M.bind({...scene,render:{...scene.render,planHash:id(99)}},graph));bad(()=>M.bind({...scene,materials:{...scene.materials,world:id(99)}},graph));bad(()=>M.bind(scene,{...graph,events:[{...event,predecessors:[id(99)]}]}));
 let s=M.newRun();const snap=(tick,feet,crossings=[],current=null)=>({world,planHash:plan,tick,feet,crossings,room:current});
 const visit=(tick,portal,direction="in",current=room)=>M.observe(b,s,snap(tick,[0,100,0],[{portal,direction}],current));
 bad(()=>M.discover(b,s));s=M.observe(b,s,snap(1,[0,0,0]));ok(s.phase===1);s=visit(2,id(10));ok(s.phase===1);
 s=visit(3,id(9));ok(s.phase===2);bad(()=>M.discover(b,s));s=visit(4,id(10));ok(s.phase===3);s=visit(5,id(11));ok(s.phase===4);
 bad(()=>M.observe(b,s,snap(4,[0,100,0])));bad(()=>M.observe(b,s,snap(5,[0,100,0],[{portal:id(11),direction:"in"}],room)));
 s=M.discover(b,s);ok(s.phase===5);bad(()=>M.note(b,s,"x".repeat(999)));bad(()=>M.note(b,s,"я".repeat(500)));bad(()=>M.note(b,s,"bad\\u0000".replace("\\u0000","\u0000")));s=M.note(b,s,"история");ok(s.phase===6&&s.notes[0].status==="unsigned-local-draft");
 s=visit(6,id(9),"out",null);ok(s.phase===6);s=visit(7,id(11),"out",null);ok(s.phase===7);s=visit(8,id(10),"out",null);ok(s.phase===8);s=M.observe(b,s,snap(9,[200,100,0],[{portal:id(9),direction:"out"}],null));ok(s.phase===9);s=M.observe(b,s,snap(10,[0,0,0]));ok(s.phase===10);ok(s.trace.length===10);
 return count;
}
console.log('PASS '+checks(s1)+' assertions');
