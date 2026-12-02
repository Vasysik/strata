// Same module is loaded in a Node Worker with only its standard global message API adapted.
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
if(isMainThread){
  const base=process.argv[2],dir=process.argv[3];
  const fixture=JSON.parse(await readFile(dir+'/source.json'));
  const ids=fixture.parcels.map(x=>x.intake.parcel_id);
  const expected=await Promise.all([0,1].map(x=>readFile(dir+`/expected-${x}.json`)));
  async function run(baseURL,parcels){
    const w=new Worker(new URL(import.meta.url),{workerData:{baseURL}});
    try{
      const results=new Map();
      await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>reject(Error('worker test timeout')),15000);
        w.once('error',reject);
        w.on('message',r=>{results.set(r.request,r);if(results.size===parcels.length){clearTimeout(timer);resolve();}});
        parcels.forEach((parcel,request)=>w.postMessage({parcel,request}));
      });
      return parcels.map((_,i)=>results.get(i));
    } finally{await w.terminate();}
  }
  const result=await run(base,[...ids,ids[0],"unsupported"]);
  for(const [i,k] of [0,1,0].entries()){
    assert(result[i].ok&&result[i].visualOnly);
    assert.deepEqual(Buffer.from(result[i].bytes),expected[k]);
    console.log(ids[k],createHash('sha256').update(expected[k]).digest('hex'));
  }
  assert(!result[3].ok);
  assert((await run(base+'bad/',ids)).every(x=>!x.ok&&x.error.includes("digest mismatch")));
}else{
  globalThis.self={location:{href:workerData.baseURL+'exterior.worker.mjs'},postMessage:(x,transfer=[])=>parentPort.postMessage(x,transfer)};
  await import('./web/exterior.worker.mjs');
  parentPort.on('message',data=>self.onmessage({data}));
}
