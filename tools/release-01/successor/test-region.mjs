import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {Worker} from 'node:worker_threads';
import {performance} from 'node:perf_hooks';
import {makeRegionCache,decodeRegion,NATURE_CONTEXT,tileKey} from './region-cache.mjs';
import {createRegionClient} from './region-client.mjs';
import {openNatureRegions} from './nature-regions.mjs';
const raw=await readFile(new URL('nature_wasm.wasm',import.meta.url));
const hash=b=>createHash('sha256').update(b).digest('hex');
const cache=await makeRegionCache(openNatureRegions,raw,{maxTiles:3,maxBytes:500000});
const a=cache.get(0,0,0),b=cache.get(1,0,0),decoded=decodeRegion(a),bd=decodeRegion(b);
assert.equal(hash(a.bytes),'9dc157160bf151945e7d7c23ef6b03f69273703adeed61d1e51145b9df9e1e86');
assert.equal(hash(a.water),'01f04492302816469e76d2b25b3f281875884077732146ab53b78407925e0b93');
for(let j=0;j<41;j++){assert.equal(decoded.heights[j*41+40],bd.heights[j*41]);assert.deepEqual(a.bytes.slice(68+(j*41+40)*32,68+(j*41+41)*32),b.bytes.slice(68+j*41*32,68+(j*41+1)*32));}
const ah=hash(a.bytes);a.bytes[68]^=255;assert.equal(hash(cache.get(0,0,0).bytes),ah);
const far=cache.get(123,-321,2),farHash=hash(far.bytes);assert.equal(far.water,null);assert(decodeRegion(far).kinds.every(k=>k===255));
cache.get(-7,9,1);cache.get(5,6,2);assert(cache.stats().tiles<=3&&cache.stats().bytes<=500000&&cache.stats().evictions>0);assert.equal(hash(cache.get(123,-321,2).bytes),farHash);
assert.throws(()=>cache.get(0,0,3));assert.throws(()=>cache.get(0.5,0,0));const corrupt=raw.slice();corrupt[100]^=1;await assert.rejects(makeRegionCache(openNatureRegions,corrupt),/digest/);
const worker=new Worker(new URL('./test-region-worker.mjs',import.meta.url));
let timerCount=0,maxGap=0,last=performance.now();const interval=setInterval(()=>{const now=performance.now();maxGap=Math.max(maxGap,now-last);last=now;timerCount++;},5);
const wrapper={postMessage:m=>worker.postMessage(m),terminate:()=>worker.terminate()};worker.on('message',m=>wrapper.onmessage({data:m}));worker.on('error',e=>wrapper.onerror(e));
const received=[];let workerStats;let resolveDone,rejectDone;const done=new Promise((r,j)=>{resolveDone=r;rejectDone=j;});const timeout=setTimeout(()=>rejectDone(Error('worker timeout')),20000);
const client=createRegionClient(wrapper,{onRegion(t,s){received.push(t.key);workerStats=s;decodeRegion(t);if(received.length===3)resolveDone();},onError(q,e){rejectDone(Error(e));}});
client.update([{rx:0,rz:0,level:0},{rx:1,rz:0,level:0}]);client.update([{rx:123,rz:-321,level:2},{rx:124,rz:-321,level:2},{rx:123,rz:-320,level:2}]);
try{await done;assert.deepEqual(received,['2:123:-321','2:124:-321','2:123:-320']);assert(timerCount>5);assert(workerStats.tiles<=24);assert.equal(client.stats().received,3);console.log(JSON.stringify({fixture:'exact A03 WASM and source water hashes',seamCells:41,arbitraryRegionHash:farHash,cache:cache.stats(),worker:workerStats,staleReplyDropped:true,mainThreadTimerTicks:timerCount,maxMainThreadTimerGapMs:maxGap,received},null,2));}finally{clearTimeout(timeout);clearInterval(interval);client.close();}
