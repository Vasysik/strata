import {createRouteTracker} from './s1-route-tracker.mjs';
function trackerTests(make){
 const z="0".repeat(64),a="a".repeat(64),b="b".repeat(64),p="1".repeat(64),q="2".repeat(64);
 const plan={origin:[1000,0,1000],rooms:[{id:a,min:[0,0,0],max:[100,200,100]},{id:b,min:[0,270,0],max:[100,500,100]}]};
 const route={edges:[{id:p,fromRoom:z,toRoom:a,points:[[-100,0,50],[50,0,50]]},{id:q,fromRoom:a,toRoom:b,points:[[50,0,50],[50,270,50]]}]};
 const t=make(plan,route),pos=(x,y,z)=>[x+1000,y,z+1000],e=(kind,portal,tick)=>({kind,portal,tick:BigInt(tick)});
 let n=0;const ok=v=>{if(!v)throw Error("tracker assertion "+n);n++};
 ok(t.observe(pos(-100,0,50),[],1).room===null);ok(t.observe(pos(-100,0,50),[e(1,p,2)],2).crossings.length===0);
 ok(t.observe(pos(50,0,50),[],3).crossings[0].direction==="in");ok(t.observe(pos(50,0,50),[e(1,q,4)],4).crossings.length===0);
 ok(t.observe(pos(50,150,50),[],5).crossings.length===0);ok(t.observe(pos(50,270,50),[],6).crossings[0].portal===q);
 ok(t.observe(pos(50,270,50),[e(2,q,7)],7).crossings.length===0);ok(t.observe(pos(50,0,50),[],8).crossings[0].direction==="out");
 ok(t.observe(pos(-100,0,50),[e(2,p,9)],9).crossings[0].direction==="out"); // active entry membership survived initial crossing
 const u=make(plan,route);u.observe(pos(-100,0,50),[e(1,p,1)],1);ok(u.observe(pos(50,0,50),[],700).crossings.length===0);
 const slow=make(plan,route);slow.observe(pos(-100,0,50),[e(1,p,1)],1);slow.observe(pos(50,0,50),[],2);slow.observe(pos(50,0,50),[e(1,q,3)],3);
 for(let tick=20;tick<=800;tick+=20)ok(slow.observe(pos(50,150,50),[],tick).crossings.length===0);
 ok(slow.observe(pos(50,270,50),[],801).crossings[0].portal===q); // long but uninterrupted real proximity
 let bad=false;try{u.observe(pos(50,0,50),[e(4,z,701)],701)}catch{bad=true}ok(bad);
 return n;
}
console.log('PASS '+trackerTests(createRouteTracker)+' assertions');
