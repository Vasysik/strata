import {preview} from './preview-state.mjs';
function previewTests(M){
 let n=0;const ok=(v)=>{if(!v)throw Error("assertion "+n);n++};const bad=f=>{let b=false;try{f()}catch{b=true}ok(b)};
 let s=M.fresh();const p={x:-.01,y:2,z:0};
 s=M.observe(s,p);ok(s.cells[0]==="-1,0");ok(M.observe(s,p)===s);s=M.observe(s,{x:48,y:2,z:-48});ok(s.cells.includes("1,-1"));
 s=M.note(s,p,"<img src=x onerror=alert(1)>");ok(s.notes[0].text.startsWith("<img"));ok(JSON.stringify(M.decode(JSON.stringify(s)))===JSON.stringify(s));
 bad(()=>M.decode(JSON.stringify({...s,world:"c1"})));bad(()=>M.note(s,{x:Infinity,y:0,z:0},"bad"));bad(()=>M.note(s,p," ".repeat(10)));bad(()=>M.note(s,p,"a".repeat(501)));bad(()=>M.decode(JSON.stringify({...s,cells:["-0,0"]})));bad(()=>M.decode(JSON.stringify({...s,settings:{...s.settings,fov:101}})));ok(!M.validKeys(["KeyM","KeyA","KeyS","KeyD"]));
 const g={schema:"a04-fixture-v1",width:2,height:2,snapshots:[{era:0,name:"one"},{era:1,name:"two"}],events:[{id:1,era:0,town:0,footprint:[0],cause:"site",typology:"house",predecessor:null},{id:2,era:1,town:0,footprint:[1],cause:"close",typology:"house",predecessor:1}]};
 ok(M.archive(g)[1].predecessor===1);bad(()=>M.archive({...g,events:[{...g.events[0],predecessor:2},g.events[1]]}));bad(()=>M.archive({...g,schema:"fake"}));
 let many=M.fresh();for(let i=0;i<5000;i++)many=M.observe(many,{x:i*48,y:0,z:0});ok(many.cells.length===4096);ok(many.route.length===1024);ok(M.validate(many).cells.length===4096);
 return n;
}
console.log('PASS '+previewTests(preview)+' assertions');
