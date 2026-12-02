import assert from 'node:assert/strict';
import {createPairedDoor} from './agd5-paired-door.mjs';
function setup(fail=''){
 const state=[7,8,9,1,1,900,0,0,1,-10,3516,0,1,392,0,1,1,1],order=[];
 let active={revision:1,west:-10},revision=1,desired,nonce,inFlight,paused=false,drawPaused=false,fatal=false,unblock;
 const wait=new Promise(resolve=>unblock=resolve);
 const get=()=>active;
 const physics={read:i=>state[i],door_prepare(r,n,d){order.push('door');if(fail==='deny')return 9;
  inFlight=r;desired=d;nonce=n;return 0;},
  validate:r=>r===inFlight?0:1,commit(){order.push('commit');return 0},
  seal(r){order.push('seal');if(fail==='seal')return 1;
   state[4]=r;state[12]=state[16]=desired;state[14]=nonce;return 0;},
  rollback(){order.push('restore-a07');return 0},abort(){order.push('abort-a07');return 0}};
 const renderer={async prepareScene(){order.push('stage-a02');await wait;return {audit:{}}},abortScene(){order.push('abort-a02')},
  commitSceneRetainingPrevious(){assert(drawPaused);order.push('retain-a02')},rollbackRetainedScene(){order.push('restore-a02')},
  sealRetainedScene(){order.push('seal-a02');if(fail==='gpu-seal')throw Error('gpu seal')}};
 const door=createPairedDoor({physics,renderer,active:get,replace(next){active=next;order.push('visible')},
  reserveRevision:()=>++revision,async build(prior,revision,variant){return {...prior,revision,variant}},
  audit(){order.push('readback');if(fail==='audit')throw Error('bad readback')},eligible:()=>true,
  pauseMotion(){paused=true},resumeMotion(){paused=false},pauseDraw(){drawPaused=true},resumeDraw(){drawPaused=false},isDisposed:()=>false,failClosed(){fatal=true}});
 return {door,state,order,get,unblock,paused:()=>paused,drawPaused:()=>drawPaused,fatal:()=>fatal};
}
const s=setup(),inProgress=s.door.toggle();
assert.equal(s.paused(),true);assert.equal(s.drawPaused(),false);assert.equal(s.get().revision,1);assert.equal(s.state[12],1);
assert.equal(await s.door.toggle(),false);s.unblock();
assert.equal(await inProgress,true);assert.equal(s.get().revision,2);assert.equal(s.state[12],2);
assert.deepEqual(s.order,['door','stage-a02','readback','commit','retain-a02','seal','seal-a02','visible']);
assert.equal(s.paused(),false);assert.equal(s.drawPaused(),false);assert.equal(await s.door.toggle(),true);
assert.equal(s.state[12],1);assert.equal(s.state[14],2);
for(const kind of ['audit','seal','gpu-seal']){
 const x=setup(kind);x.unblock();await assert.rejects(x.door.toggle());assert.equal(x.get().revision,1);
 assert.equal(x.fatal(),kind==='gpu-seal');assert.equal(x.drawPaused(),kind==='gpu-seal');
 if(kind==='audit')assert.deepEqual(x.order.slice(-2),['abort-a02','abort-a07']);
 if(kind==='seal')assert.deepEqual(x.order.slice(-2),['restore-a02','restore-a07']);
}
const d=setup('deny');assert.equal(await d.door.toggle(),false);assert.deepEqual(d.order,['door']);
const e=setup();e.state[17]=3;assert.equal(await e.door.toggle(),false);assert.deepEqual(e.order,[]);
console.log('AGD5 transaction adapter PASS: both desired states, async old pose, auth denial, busy input, audit rollback, dual rollback and failed-seal hold');
