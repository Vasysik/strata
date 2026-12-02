// Coordinator regression only. GPU and physical producer admission stay covered
// by the original real-browser tests; these doubles control async order.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const {createDistrictStream}=await import(pathToFileURL(resolve(process.argv[2],'district-stream.mjs')));
const deferred=()=>{let resolve,reject;const promise=new Promise((r,j)=>{resolve=r;reject=j});return {promise,resolve,reject}};
const wait=async f=>{for(let i=0;i<1000;i++){if(f())return;await new Promise(r=>setTimeout(r,1));}throw Error('test timeout');};
let x=0,revision=1,staged=0,prepared=0,gpu=1,paused=true,failPrepare=false;
let sourceWait=deferred(),gpuWait=deferred();const commits=[];
const snapshot=()=>({tick:1n,pose:{feet:[BigInt(x),0n,0n],velocity:[0,0,0],stance:0,yaw:0,pitch:0},eye:163,recoveries:0n,droppedEvents:0n});
const key=feet=>String(feet[0]);
const window=(k,r)=>({key:k,revision:r,physics:{revision:r},render:{revision:r},fullCatalog:{},nearCatalog:{}});
const source={build:async(feet,r)=>{const k=key(feet);await sourceWait.promise;return window(k,r)},windowKey:key,verifyAudit:async()=>({}),stats:()=>({}),close(){}};
const renderer={auditGpu:async()=>({}),pause:v=>{paused=v},async prepareScene(spec){assert(!paused);await gpuWait.promise;staged=spec.revision;return {audit:{}}},commitScene(r){assert.equal(staged,r);gpu=r;staged=0;commits.push('gpu:'+r)},abortScene(r){assert.equal(staged,r);staged=0}};
const sim={snapshot,loadDistrict:()=>snapshot(),streamStatus:()=>({revision,blocked:false}),prepareDistrict(p){if(failPrepare)throw Error('bad physical source');prepared=p.revision;},validateDistrict(r){assert.equal(r,prepared)},commitDistrict(r){assert.equal(gpu,r);assert.equal(r,prepared);revision=r;prepared=0;commits.push('physics:'+r);return snapshot()},abortDistrict(){prepared=0}};
const stream=await createDistrictStream({renderer,sim,source,initial:window('0',1)});stream.setPlaying(true);
// An in-flight old window must never replace a newer real position.
x=1;stream.update(snapshot().pose.feet);x=2;sourceWait.resolve();await wait(()=>stream.heartbeat().staleBuilds===1);await stream.audit();assert.equal(revision,1);assert.equal(gpu,1);assert.deepEqual(commits,[]);
// Old drawable scene stays live during GPU preparation, physics is blocked.
sourceWait=deferred();stream.update(snapshot().pose.feet);sourceWait.resolve();await wait(()=>stream.blocked());assert.equal(paused,false);assert.equal(revision,1);assert.equal(gpu,1);assert.equal(stream.active().key,'0');gpuWait.resolve();await stream.audit();assert.equal(stream.active().key,'2');assert.deepEqual(commits,['gpu:3','physics:3']);assert.equal(stream.heartbeat().commits,2);
// Invalid physical prepare leaves the exact previously committed GPU active.
sourceWait=deferred();gpuWait=deferred();failPrepare=true;x=3;stream.update(snapshot().pose.feet);sourceWait.resolve();await wait(()=>stream.blocked());gpuWait.resolve();await assert.rejects(stream.audit(),/bad physical source/);assert.equal(revision,3);assert.equal(gpu,3);assert.equal(staged,0);assert(paused);stream.close();console.log('PASS stale window rejection, live old drawing, ordered atomic commit, physical rejection');
