import hashlib
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

url,out,site=sys.argv[1:]
out=Path(out)
out.mkdir(exist_ok=True)
catalog_hash=hashlib.sha256((Path(site)/"catalog.json").read_bytes()).hexdigest()
results={}
with sync_playwright() as p:
    for name in ("chromium","firefox"):
        browser=getattr(p,name).launch()
        page=browser.new_page()
        page.goto(url+"/")
        result=page.evaluate("""async ({base,catalogHash})=>{
            const {openTerrainPages}=await import(base+"/terrain-stream.mjs");
            const {openWorldRuntime,createChunkStream}=await import(base+"/world-stream.mjs");
            const W="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b";
            const need=(x,m)=>{if(!x)throw Error(m)};
            const get=async f=>new Uint8Array(await (await fetch(base+"/"+f)).arrayBuffer());
            const world=await openWorldRuntime(await get("strata_web.wasm"),{worldId:W,manifest:await get("manifest.bin"),generator:await get("generator.txt"),parameters:await get("params.txt")});
            const provider=await openTerrainPages(base+"/",W,catalogHash);
            const stream=createChunkStream(world,{expectedHash:provider.expectedHash,getTile:provider.getTile,maxInflight:4});
            const visited=new Map();
            let requests=0,maxRecords=0,maxLod=0,maxResidentBytes=0;
            async function step(x,z,l){
                stream.update(BigInt(x*10000+5000),BigInt(z*10000+5000),2,6,l);
                const ready=await stream.settle();need(ready.ready,"A01 rejected page "+JSON.stringify(stream.errors()));
                const win=await provider.projectAdmitted(stream.tiles());
                need(win.renderRecords.length===win.physicsTiles.length&&win.renderRecords.length===25,"window count");
                maxRecords=Math.max(maxRecords,win.renderRecords.length);
                maxLod=Math.max(maxLod,...win.renderOnlyLod.boundsCm);
                maxResidentBytes=Math.max(maxResidentBytes,ready.residentBytes);
                for(let i=0;i<win.renderRecords.length;i++){
                    const r=win.renderRecords[i],t=win.physicsTiles[i],k=[l,...t.chunk].join(",");
                    need(r.sourceHash===t.sourceHash&&r.bytes.length===1057,"consumer identity");
                    if(visited.has(k))need(visited.get(k)===r.sourceHash,"order dependence");
                    visited.set(k,r.sourceHash);
                }
                requests++;
            }
            const path=[];
            for(let z=2;z<40;z+=5)for(let x=-38;x<40;x+=5)path.push([x,z]);
            for(const l of [1,0]){
                for(const [x,z] of path)await step(x,z,l);
                for(const [x,z] of [...path].reverse())await step(x,z,l);
            }
            need(visited.size===6400,"coverage "+visited.size);
            stream.update(45000n,175000n,2,6,1);
            need((await stream.settle()).ready,"parcel window");
            const near=await provider.projectAdmitted(stream.tiles());
            need(near.physicsTiles.some(t=>t.chunk[0]===4&&t.chunk[1]===17&&t.sourceHash==="ffdd71562d35fa66d97cb0927e53c6fa8730e89f9a2c6d98d9fd30caed51e43b"),"selected parcel tile");
            // Move while a request is outstanding; A01 alone owns cancellation.
            stream.update(-350000n,25000n,2,6,1);
            stream.update(45000n,175000n,2,6,1);
            need((await stream.settle()).ready,"stale replacement");
            need(stream.tiles().every(t=>t.request.cx>=2n&&t.request.cx<=6n&&t.request.cz>=15n&&t.request.cz<=19n),"stale tile");
            let rejected=0;
            for(const request of [{cx:40n,cz:0n,epoch:6,layer:1},{cx:-41n,cz:0n,epoch:6,layer:1},{cx:0n,cz:0n,epoch:5,layer:1}]){
                try{await provider.getTile(request)}catch(e){rejected++;}
            }
            need(rejected===3,"bounds/epoch");
            try{await openTerrainPages(base+"/",W,"0".repeat(64));throw Error("accepted catalog tamper")}catch(e){need(e.message==="independent catalog hash","catalog rejection")}
            const bad=await openTerrainPages(base+"/",W,catalogHash,{fetcher:async(url,opt)=>{
                const r=await fetch(url,opt);
                if(url.pathname.includes("/pages/")){const b=new Uint8Array(await r.arrayBuffer());b[100]^=1;return new Response(b)}
                return r;
            }});
            try{await bad.getTile({cx:0n,cz:1n,epoch:6,layer:1});throw Error("accepted tamper")}catch(e){need(e.message==="page hash","wrong tamper rejection")}
            const stats=provider.stats();need(stats.peakPages<=8&&stats.pageCacheBytes<=211400&&stats.peakPendingPages<=4,"cache budget");
            stream.dispose();await stream.settle();world.close();
            return {world:W,visited:visited.size,windows:requests,maxRecords,maxLodBoundCm:maxLod,maxResidentBytes,peakPages:stats.peakPages,pageCacheBytes:stats.pageCacheBytes,peakPendingPages:stats.peakPendingPages,pagesFetched:stats.pagesFetched,pageHits:stats.pageHits,rejected,corruptPage:"rejected",stale:"rejected",catalog:"verified"};
        }""",{"base":url,"catalogHash":catalog_hash})
        results[name]={"version":browser.version,**result}
        browser.close()
(out/"browser-results.json").write_text(json.dumps(results,indent=2)+"\n")
print(json.dumps(results,indent=2))
