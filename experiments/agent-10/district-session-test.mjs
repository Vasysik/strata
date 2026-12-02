import assert from 'node:assert/strict';
import {createDistrictSession} from './district-session.mjs';
// Unit protocol doubles, NOT a renderer/controller or product acceptance.
const id=n=>n.toString(16).padStart(64,'0'),world=id(1);
const mk=(revision,keys,plans=[id(2)])=>{
 const tileHashes=Object.fromEntries(keys.map(k=>[k,id(100+Number(k.split(',')[0]))]));
 const expected={worldId:world,planHashes:plans,tileHashes};
 return {expected,render:{expected,revision},physics:{worldId:world,revision,plans:plans.map(sourceHash=>({plan:{worldId:world,sourceHash},colliders:[{sourceHash}]})),tiles:Object.entries(tileHashes).map(([k,sourceHash])=>({worldId:world,sourceHash,chunk:k.split(',').map(Number)}))}};
};
let first=mk(0,['0,0','1,0']),next=mk(1,['0,0','1,0','2,0'],[id(2),id(3)]);
let gpu=first.render,revision=-1,failAudit=false,rejectReplace=false,mutate=false,blocked=false,steps=0,paused=true,stops=0,pose={pose:{feet:[1n,0n,1n],yaw:0,pitch:0,velocity:[0,0,0],stance:0,flags:0},feet:[.01,0,.01],eye:[.01,1.63,.01],velocity:[0,0,0],tick:5n,recoveries:0n,droppedEvents:0n,grounded:true};
const renderer={pause:v=>paused=v,async replaceScene(s){gpu=s;},async auditGpu(){return {backend:'WebGL2',sourceCatalog:gpu.expected};}};
const physics={snapshot:()=>pose,streamStatus:()=>({revision,blocked}),loadDistrict(w){revision=w.revision;return pose;},replaceDistrict(w){if(rejectReplace)throw Error('physics admission rejected');revision=w.revision;if(mutate)pose={...pose,tick:pose.tick+1n};},advance(){steps++;return pose;}};
let verifyCount=0,fetch=async()=>next;
const s=createDistrictSession({world,renderer,physics,fetchWindow:(...a)=>fetch(...a),verifyGpu:async(a,w)=>{verifyCount++;if(failAudit&&w!==first)throw Error('Independent stream hash mismatch');},pauseInput:()=>stops++});
await s.installInitial(first);assert.equal(s.status().revision,0);s.resume();assert.equal(paused,false);
failAudit=true;await assert.rejects(s.requestAt([1,0,1]),/stream hash/);assert.equal(gpu,first.render);assert.equal(revision,0);assert.equal(s.status().fatal,false);failAudit=false;
rejectReplace=true;await assert.rejects(s.requestAt([1,0,1]),/admission/);assert.equal(gpu,first.render);assert.equal(revision,0);rejectReplace=false;
let finish;fetch=()=>new Promise(r=>finish=r);const old=s.requestAt([1,0,1]);fetch=async()=>next;
assert.equal(await s.requestAt([1,0,1]),true);finish(next);assert.equal(await old,false);assert.equal(revision,1);assert.equal(s.status().revision,1);
s.resume();assert.equal(s.advance({ns:1,input:{}}),pose);assert.equal(steps,1);
blocked=true;s.advance({ns:1,input:{}});assert.equal(s.advance({ns:1,input:{}}),null);assert.equal(steps,2);assert.throws(()=>s.resume());
blocked=false;next=mk(2,['0,0','2,0','3,0'],[id(2),id(3)]);mutate=true;
await assert.rejects(s.requestAt([1,0,1]),/continuous state/);assert.equal(s.status().fatal,true);assert.throws(()=>s.resume());assert.throws(()=>s.advance({ns:1,input:{}}));
assert.ok(verifyCount>=6&&stops>=5);s.close();
console.log('PASS district orchestration: real API contract doubles, no city/GPU/physics claim');
