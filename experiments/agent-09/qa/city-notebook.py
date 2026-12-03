"""Browser acceptance for the multi-region adapter on the exact A10 004 game.
Uses the actual site, not a rebuilt or fake game. The adapter is loaded by a
test-only HTTP route, not injected into shipped UI. No claim of route acceptance.
"""
import argparse
import hashlib
import json
import pathlib
import tempfile
import threading
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
BUILD="e999197905f8b03193042ae8600257567bc104c4"
ZIP_SHA="cc0f7f91b69677a2ecb9300a12b17f18916b4333ce550b4793c49c282dc97dd7"
MANIFEST="78d623e423a654c8272bac3db6e1d980c5a1c2331815655185954d516a10f08d"
WASM="3d9a6540f0800a42fa3b2215d875f7d570eb281ad9995a14a89d30199fb9ee84"
OUTBOX="521c1e60d6f95c7c3bab4a59bc291e5d2527170fb05f65d2dba8b5df5385162d"

def sha(b):return hashlib.sha256(b).hexdigest()
def unpack(archive,root):
    with archive.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest()==ZIP_SHA
    with zipfile.ZipFile(archive) as z:
        names=[n for n in z.namelist() if n.startswith("site/") and not n.endswith("/")]
        assert len(names)==len(set(names)) and names
        for n in names:
            p=(root/n.removeprefix("site/")).resolve()
            assert p.is_relative_to(root)
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(z.read(n))
    b=json.loads((root/"build.json").read_text())
    assert b["world_id"]==WORLD and b["commit"]==BUILD and b["network"]=="offline"
    assert b["storage"]["replicated"]==0 and b["storage"]["artifact"]==15542580370
    for name,digest in b["assets"].items():assert sha((root/name).read_bytes())==digest,name
    for name,digest in b["legacy"]["files"].items():assert sha((root/"legacy"/name).read_bytes())==digest,name
    assert sha((root/"manifest.bin").read_bytes())==MANIFEST
    assert sha((root/"storage/outbox.mjs").read_bytes())==OUTBOX
    assert sha((root/"storage/strata_a09_signed_log.wasm").read_bytes())==WASM
    return b

OPEN="""async world=>{
 const {WorldNotebook,regionForPosition}=await import('/storage/world-notebook.mjs');
 const {EventCodec,IndexedOutbox}=await import('/storage/outbox.mjs');
 const read=async n=>new Uint8Array(await (await fetch('/'+n)).arrayBuffer());
 const options={manifest:await read('manifest.bin'),generator:await read('generator.txt'),parameters:await read('params.txt'),expectedWorld:world,initialPosition:[49500n,24640n,175425n]};
 const box=await WorldNotebook.open(options);
 window.cityQA={box,WorldNotebook,EventCodec,IndexedOutbox,options,regionForPosition};
}"""
POS=[[49500,24640,175425],[-1,24640,175425],[49500,24640,175425],[-400000,24640,175425],[400000,24640,175425]]
TEXT=["existing 004 apartment note","west region","return east","west edge","next region marker"]
# These extra points are C1 boundary test vectors, not claims of walkable city geometry.

def verify(entries,region,texts,counters):
    assert [e["counter"] for e in entries]==[str(c) for c in counters]
    assert len(entries)==len(texts)
    prev="0"*64;authors=set()
    for e,text in zip(entries,texts):
        frame=bytes.fromhex(e["frameHex"]);body,sig=frame[:-64],frame[-64:]
        assert body[:8]==b"STSE\x01\x00\x00\x00" and body[8:40].hex()==WORLD
        assert e["region"]==list(map(str,region))
        assert [int.from_bytes(body[i:i+8],"little",signed=True) for i in [40,48]]==region
        assert body[96:128].hex()==e["prev"]==prev
        assert int.from_bytes(body[88:96],"little")==int(e["counter"])
        assert body[194:].decode()==text
        assert body[160]==e["kind"] and body[161]==1
        assert e["id"]==sha(b"STRATA/event-id/C1\0"+body)
        assert e["replicated"]==0 and e["state"]=="pending"
        author=body[56:88];authors.add(author.hex())
        Ed25519PublicKey.from_public_bytes(author).verify(sig,b"STRATA/event-sign/C1\0"+body)
        prev=e["id"]
    assert len(authors)==1
    return next(iter(authors))

def run(root,adapter,out,engine):
    out.mkdir(parents=True,exist_ok=False)
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}/"
    result={"status":"FAIL","browser":engine,"world":WORLD,"build":BUILD,
            "game_route_accepted":False,"adapter_game_ui_shipped":False,"E1_enabled":False}
    external=[];errors=[]
    try:
        with sync_playwright() as pw:
            browser=getattr(pw,engine).launch(**({"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}} if engine=="firefox" else {}))
            result["browser_version"]=browser.version
            result["browser_profile"]="headed Xvfb, webgl.force-enabled=true" if engine=="firefox" else "default headless"
            ctx=browser.new_context(viewport={"width":1280,"height":720})
            def route(r):
                if r.request.url==base+"storage/world-notebook.mjs":
                    r.fulfill(path=str(adapter),content_type="text/javascript")
                elif r.request.url.startswith(base):r.continue_()
                else:external.append(r.request.url);r.abort()
            ctx.route("**/*",route)
            page=ctx.new_page()
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("websocket",lambda ws:external.append(ws.url))
            page.goto(base+"?qa=1")
            try:
                page.wait_for_function("window.STRATA_S1_QA && STRATA_S1_QA().ready",timeout=60000)
            except Exception:
                result["boot_error"]={"status":page.locator("#status").inner_text(),"error":page.locator("#error").inner_text(),"state":page.evaluate("window.STRATA_S1_QA?.()")}
                page.screenshot(path=str(out/"boot-failure.png"))
                raise
            start=page.evaluate("STRATA_S1_QA()")
            assert start["world"]==WORLD and start["notes"]==0 and start["replicated"]==0
            assert page.evaluate("STRATA_S1_GPU_AUDIT()")["backend"]=="WebGL2"
            page.screenshot(path=str(out/"actual-game.png"))
            # Existing A09 code writes a note first. No simulated IDB or key export.
            page.evaluate(OPEN,WORLD)
            page.evaluate("""async ({p,t})=>{
              const q=cityQA,c=new q.EventCodec((await WebAssembly.instantiate(
                await (await fetch('/storage/strata_a09_signed_log.wasm')).arrayBuffer(),{})).instance,
                q.options.manifest,[0n,0n]);
              const b=await q.IndexedOutbox.open(c);try{await b.appendNote(p.map(BigInt),t);}finally{b.close();}
            }""",{"p":POS[0],"t":TEXT[0]})
            assert page.evaluate("cityQA.box.regions()")["regions"][0]["region"]==["0","0"]
            for i in range(1,len(POS)):
                e=page.evaluate("async ({p,t,k})=>{const e=await cityQA.box.append(p.map(BigInt),t,k);return {id:e.id,replicated:e.replicated};}",
                                {"p":POS[i],"t":TEXT[i],"k":2 if i==4 else 1})
                assert e["replicated"]==0
            async_dump="""async ()=>{
              const b=cityQA.box,out=[];let cursor=null;
              do {const p=await b.regions(cursor,1);out.push(...p.regions);cursor=p.next;}while(cursor!==null);
              const hex=x=>Array.from(x,v=>v.toString(16).padStart(2,'0')).join('');
              const rows={};for(const r of out){rows[r.region.join(',')]=(await b.readRegion(r.region.map(BigInt))).map(({frame,...e})=>({...e,frameHex:hex(frame)}));}
              return {regions:out,rows};
            }"""
            data=page.evaluate(async_dump)
            assert len(data["regions"])==3
            authors=[verify(data["rows"]["0,0"],[0,0],[TEXT[0],TEXT[2]],[1,2]),
                     verify(data["rows"]["-1,0"],[-1,0],[TEXT[1],TEXT[3]],[1,2]),
                     verify(data["rows"]["1,0"],[1,0],[TEXT[4]],[1])]
            assert len(set(authors))==3 # explicit region-local identity, not global identity.
            # Two independent adapter opens sharing the same accepted DB serialize same-region appends.
            assert page.evaluate("""async()=>{
              const q=cityQA,other=await q.WorldNotebook.open(q.options);
              try{const p=[-1n,24640n,175425n],v=await Promise.all([q.box.append(p,'concurrent A'),other.append(p,'concurrent B')]);return v.map(x=>Number(x.counter)).sort((a,b)=>a-b);}
              finally{other.close();}
            }""")==[3,4]
            data=page.evaluate(async_dump)
            west=data["rows"]["-1,0"]
            ordered=[bytes.fromhex(e["frameHex"])[194:-64].decode() for e in west]
            assert set(ordered[2:])=={"concurrent A","concurrent B"}
            verify(west,[-1,0],ordered,[1,2,3,4])
            assert page.evaluate("""async()=>{
              const q=cityQA;let rejected=0;
              for(const opts of [{...q.options,expectedWorld:'0'.repeat(64)},
                {...q.options,generator:new Uint8Array([0])}]){
                try{const bad=await q.WorldNotebook.open(opts);bad.close();}catch(e){rejected++;}
              }
              try{await q.box.regions(null,65);}catch(e){rejected++;}
              try{await q.box.append([1n<<62n,0n,0n],'invalid');}catch(e){rejected++;}
              return rejected;
            }""")==4
            # Actual 004 game's accepted room notebook reads the two old-format region0
            # events written by old and new APIs when it reboots. Marker remains in region1.
            page.reload()
            page.wait_for_function("STRATA_S1_QA().ready",timeout=60000)
            snap=page.evaluate("STRATA_S1_QA()")
            assert snap["notes"]==2 and snap["replicated"]==0
            assert [x["frameHex"] for x in snap["signed"]]==[x["frameHex"] for x in data["rows"]["0,0"]]
            page.locator('[data-tab="notebook"]').click()
            page.screenshot(path=str(out/"actual-game-reloaded-notes.png"))
            page.evaluate(OPEN,WORLD)
            assert page.evaluate(async_dump)==data
            # Tamper a WEST event only. East game remains usable, west is fail-closed.
            page.evaluate("""async world=>{
              const db=cityQA.box.box.db;await new Promise((ok,no)=>{
                const tx=db.transaction('outbox','readwrite'),s=tx.objectStore('outbox'),key=world+':-1:0',g=s.get(key);
                g.onsuccess=()=>{const r=g.result;r.frames[1][r.frames[1].length-1]^=1;s.put(r,key);};
                tx.oncomplete=ok;tx.onabort=()=>no(tx.error);
              });
            }""",WORLD)
            page.reload()
            page.wait_for_function("STRATA_S1_QA().ready",timeout=60000)
            page.evaluate(OPEN,WORLD)
            assert page.evaluate("""async()=>{
              const b=cityQA.box;let n=0;
              for(const f of [()=>b.readRegion([-1n,0n]),()=>b.append([-1n,24640n,175425n],'bad')]){
                try{await f();}catch(e){if(String(e).includes('A09 rejected input'))n++;}
              }return n===2&&(await b.readRegion([0n,0n])).length===2&&(await b.readRegion([1n,0n])).length===1;
            }""")
            # Verify corrupt evidence is retained, no automatic repair/drop.
            raw=page.evaluate("""async world=>{
              const db=cityQA.box.box.db;return await new Promise((ok,no)=>{
                const t=db.transaction('outbox','readonly'),g=t.objectStore('outbox').get(world+':-1:0');
                g.onsuccess=()=>ok({counter:String(g.result.counter),frames:g.result.frames.map(f=>Array.from(f,b=>b.toString(16).padStart(2,'0')).join(''))});
                g.onerror=()=>no(g.error);
              });
            }""",WORLD)
            expected=[e["frameHex"] for e in west];damaged=bytearray.fromhex(expected[1]);damaged[-1]^=1;expected[1]=damaged.hex()
            assert raw=={"counter":"4","frames":expected}
            assert not errors and not external,(errors,external)
            result.update(status="PASS",notes=7,regions=3,game_reads_existing_region_history=True,
                          reload_exact=True,concurrent_counters=[3,4],tamper_isolated=True,
                          independent_signature_checks=7,replicated=0,external=external,page_errors=errors)
            (out/"history.json").write_text(json.dumps(data,indent=2))
            ctx.close();browser.close()
    finally:
        (out/"result.json").write_text(json.dumps(result,indent=2))
        server.shutdown();server.server_close()
    print(engine,"PASS 7 exact signed frames, 3 regions, actual 004 game reload, tamper isolated",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--archive",required=True,type=pathlib.Path)
    p.add_argument("--adapter",required=True,type=pathlib.Path)
    p.add_argument("--out",required=True,type=pathlib.Path)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp).resolve()
        b=unpack(args.archive,root)
        (args.out/"build.json").write_text(json.dumps(b,indent=2))
        for engine in ("chromium","firefox"):run(root,args.adapter.resolve(),args.out/engine,engine)
