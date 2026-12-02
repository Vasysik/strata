import assert from "node:assert/strict";
import {createHorizonStream} from "./horizon.mjs";
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const loaded=new Set(),pending=new Set();let peak=0,cancels=0;
const renderer={
 async putVisual(key,spec,expected,signal){signal.throwIfAborted();pending.add(key);peak=Math.max(peak,pending.size);await sleep(3);pending.delete(key);signal.throwIfAborted();loaded.add(key);},
 evictVisual:key=>loaded.delete(key),visualStats:()=>({resident:loaded.size}),auditVisual:()=>[...loaded].sort()
};
const provider={
 candidates:eye=>eye[0]===0?[{key:"a"},{key:"b"}]:eye[0]===10000?[{key:"b"},{key:"c"}]:[{key:"d"}],
 async load(c,signal){await sleep(5);signal.throwIfAborted();return {spec:{}};}
};
const stream=createHorizonStream(renderer,provider);
stream.update([0,0,0]);await sleep(2);stream.update([10000,0,0]);
for(let i=0;i<100&&!stream.stats().settled;i++)await sleep(5);
assert.deepEqual(await stream.audit(),["b","c"]);assert.equal(peak,1);assert.ok(stream.stats().cancelled>=1);
stream.update([10001,0,0]);assert.equal(stream.stats().generation,2);
stream.update([20000,0,0]);for(let i=0;i<100&&!stream.stats().settled;i++)await sleep(5);
assert.deepEqual(await stream.audit(),["d"]);assert.equal(stream.stats().evictions,2);
stream.close();assert.equal(loaded.size,0);
console.log("Horizon scheduler: stale cancellation, bounded single upload, retention, eviction, dispose PASS");
