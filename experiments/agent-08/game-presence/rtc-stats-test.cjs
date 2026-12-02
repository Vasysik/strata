// Execute the actual client selector in an isolated JS context (structural unit test).
// Browser/RTC acceptance is separate, never substituted by this fixture.
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const context=vm.createContext({document:{getElementById:()=>null},HTMLCanvasElement:class{},window:{},setInterval:()=>{},console,TextEncoder,Uint8Array});
vm.runInContext(fs.readFileSync(path.join(__dirname,"../web/client.js"),"utf8"),context);
const choose=vm.runInContext("selectedIcePair",context);
const pair=(id,fields={})=>({id,type:"candidate-pair",...fields});
const stats=(...rows)=>new Map(rows.map(r=>[r.id,r]));
assert.equal(choose(stats(pair("a"),{id:"t",type:"transport",selectedCandidatePairId:"a"})).selection,"transport");
assert.equal(choose(stats(pair("a",{selected:true}),pair("b",{nominated:true}))).pair.id,"a");
assert.equal(choose(stats(pair("a",{selected:true}))).selection,"firefox-selected");
assert.equal(choose(stats(pair("a",{nominated:true,state:"succeeded",bytesSent:999}))),null);
assert.equal(choose(stats(pair("a",{selected:true}),pair("b",{selected:true}))),null);
assert.equal(choose(stats(pair("a"),pair("b"),{id:"t",type:"transport",selectedCandidatePairId:"a"},{id:"u",type:"transport",selectedCandidatePairId:"b"})),null);
assert.equal(choose(stats(pair("a",{selected:true}),pair("b"),{id:"t",type:"transport",selectedCandidatePairId:"b"})).pair.id,"b");
console.log("7 selected-pair selector checks PASS (not browser evidence)");
