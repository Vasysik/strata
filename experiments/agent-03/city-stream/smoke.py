import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

url,out=sys.argv[1:]
out=Path(out)
out.mkdir(exist_ok=True)
results={}
with sync_playwright() as p:
    for name in ("chromium","firefox"):
        browser=getattr(p,name).launch()
        page=browser.new_page()
        page.goto(url+"/catalog.json")
        result=page.evaluate("""async base=>{
            const {openTerrainStream}=await import(base+"/terrain-stream.mjs");
            const W="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b";
            const s=await openTerrainStream(base+"/",W);
            const need=(x,m)=>{if(!x)throw Error(m)};
            const visited=new Map();
            let requests=0,maxRecords=0,maxLod=0;
            async function step(x,z,l){
                const win=await s.prepare(x*10000+5000,z*10000+5000,l);
                need(win.renderRecords.length===win.physicsTiles.length&&win.renderRecords.length<=25,"window count");
                maxRecords=Math.max(maxRecords,win.renderRecords.length);
                maxLod=Math.max(maxLod,...win.renderOnlyLod.boundsCm);
                for(let i=0;i<win.renderRecords.length;i++){
                    const r=win.renderRecords[i],t=win.physicsTiles[i],k=[l,...t.chunk].join(",");
                    need(r.sourceHash===t.sourceHash&&r.bytes.length===1057,"consumer identity");
                    if(visited.has(k))need(visited.get(k)===r.sourceHash,"order dependence");
                    visited.set(k,r.sourceHash);
                }
                const a=s.commit(win.token);need(a.hashes.length===win.physicsTiles.length,"commit");
                requests++;
            }
            // Traverse both regions and revisit in reverse, including x=0 seam.
            const path=[];
            for(let z=2;z<40;z+=5)for(let x=-38;x<40;x+=5)path.push([x,z]);
            for(const l of [1,0]){
                for(const [x,z] of path)await step(x,z,l);
                for(const [x,z] of [...path].reverse())await step(x,z,l);
            }
            need(visited.size===6400,"coverage "+visited.size);
            const near=await s.prepare(45000,175000,1);
            need(near.physicsTiles.some(t=>t.chunk[0]===4&&t.chunk[1]===17&&t.sourceHash==="ffdd71562d35fa66d97cb0927e53c6fa8730e89f9a2c6d98d9fd30caed51e43b"),"selected parcel tile");
            const old=s.stats().active;
            s.abort(near.token);need(s.stats().active.token===old.token,"abort lost active");
            let rejected=0;
            for(const action of [()=>s.prepare(400000,0),()=>s.prepare(-400001,0),()=>s.commit(near.token)]){
                try{await action()}catch(e){rejected++;}
            }
            need(rejected===3,"bounds/transaction");
            const bad=await openTerrainStream(base+"/",W,{fetcher:async(url,opt)=>{
                const r=await fetch(url,opt);
                if(url.pathname.includes("/pages/")){const b=new Uint8Array(await r.arrayBuffer());b[100]^=1;return new Response(b)}
                return r;
            }});
            try{await bad.prepare(0,10000);throw Error("accepted tamper")}catch(e){need(e.message==="page hash","wrong tamper rejection")}
            const stats=s.stats();need(stats.peakPages<=8&&stats.pageCacheBytes<=211400,"cache budget");
            return {world:W,visited:visited.size,windows:requests,maxRecords,maxLodBoundCm:maxLod,peakPages:stats.peakPages,pageCacheBytes:stats.pageCacheBytes,pagesFetched:stats.pagesFetched,rejected,corruptPage:"rejected"};
        }""",url)
        results[name]={"version":browser.version,**result}
        browser.close()
(out/"browser-results.json").write_text(json.dumps(results,indent=2)+"\n")
print(json.dumps(results,indent=2))
