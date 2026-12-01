"""Review-only actual RTC E1 + A09 disk adapter. Four local contexts, not independent hosts."""
import hashlib
import json
import pathlib
import subprocess
import sys
from playwright.sync_api import sync_playwright

a08, stage, out = map(lambda x: pathlib.Path(x).resolve(), sys.argv[1:])
sys.path.insert(0, str(a08))
from smoke import launch, WORLD  # noqa: E402

out.mkdir(parents=True, exist_ok=True)
exe = stage / "target/debug/e1-storage"
manifest = stage / "manifest.hex"
wasm = stage / "target/wasm32-unknown-unknown/release/strata_a08_canonical_bridge.wasm"
region = ["-1", "2"]
m = list(bytes.fromhex(manifest.read_text().strip()))
sample = json.loads((stage / "a07-pose.json").read_text())

def native(i, operation, args=(), input_text=""):
    p = subprocess.run(
        [str(exe), str(out / f"replica-{i}.snapshot"), str(manifest), *region,
         operation, *args], input=input_text, text=True, capture_output=True,
        timeout=15, check=True,
    )
    return p.stdout.strip().splitlines()

def rows(lines):
    return [dict(zip(("id", "digest"), line.split())) for line in lines]

def pairs(entries):
    return "\n".join(e["id"] + " " + e["digest"] for e in entries)

def storage(i, op, r, data):
    assert r == region
    if op == "inventory":
        head, *rest = native(i, op, [data[0] or "-", data[1] or "-"])
        snapshot, more, restart = head.split()
        return dict(snapshot=snapshot, more=more == "1", restart=restart == "1", entries=rows(rest))
    if op == "wants":
        return rows(native(i, op, input_text=pairs(data)))
    if op == "exact":
        return native(i, op, [data["id"], data["digest"]])[0]
    if op == "batch":
        return [dict(zip(("id", "digest", "evidence", "status"), line.split()))
                for line in native(i, op, input_text="\n".join(
                    e["id"] + " " + e["digest"] + " " + e["frame"] for e in data))]
    raise AssertionError(op)

nodes = []
try:
    nodes.append(launch(8081))
    nodes.append(launch(8082))
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        contexts = [browser.new_context() for _ in range(4)]
        pages = [c.new_page() for c in contexts]
        for i, page in enumerate(pages):
            page.route("**/a08-bridge.wasm", lambda route: route.fulfill(path=str(wasm), content_type="application/wasm"))
            page.route("**/a09-proof.wasm", lambda route: route.fulfill(path=str(stage / "a09-proof.wasm"), content_type="application/wasm"))
            page.route("**/a09-outbox.mjs", lambda route: route.fulfill(path=str(stage / "a09-outbox.mjs"), content_type="text/javascript"))
            page.expose_binding("a09Disk", lambda _, op, r, data, i=i: storage(i, op, r, data))
            page.goto("http://127.0.0.1:8081")
        # A note is actually signed and saved in A09 IndexedDB, then recovered
        # byte-for-byte before being offered from an actual native source file.
        note = pages[0].evaluate("""async manifest => {
          const {EventCodec,IndexedOutbox}=await import("./a09-outbox.mjs");
          const codec=await EventCodec.load("./a09-proof.wasm",new Uint8Array(manifest),[-1n,2n]);
          const q=await IndexedOutbox.open(codec,"a09-e1-review");
          const n=await q.appendNote([-1n,20n,800000n],"E1 real RTC review");
          q.close();return {id:n.id,frame:Array.from(n.frame),replicated:n.replicated};
        }""", m)
        pages[0].reload()
        restored = pages[0].evaluate("""async manifest => {
          const {EventCodec,IndexedOutbox}=await import("./a09-outbox.mjs");
          const codec=await EventCodec.load("./a09-proof.wasm",new Uint8Array(manifest),[-1n,2n]);
          const q=await IndexedOutbox.open(codec,"a09-e1-review");
          const events=await q.pending();q.close();
          return events.map(n=>({id:n.id,frame:Array.from(n.frame),replicated:n.replicated}));
        }""", m)
        assert restored == [note] and note["replicated"] == 0
        frame = bytes(note["frame"])
        digest = hashlib.sha256(frame).hexdigest()
        assert native(0, "batch", input_text=f'{note["id"]} {digest} {frame.hex()}')[0].endswith(" persisted applied")
        keys = []
        for page in pages:
            page.add_script_tag(path=str(a08 / "web/codec.js"))
            page.add_script_tag(path=str(a08 / "web/e1.js"))
            keys.append(page.evaluate("""async () => {
              window.reviewIdentity=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
              return Array.from(new Uint8Array(await crypto.subtle.exportKey("raw",reviewIdentity.publicKey)), b=>b.toString(16).padStart(2,"0")).join("");
            }"""))
        assert len(set(keys)) == 4
        groups = [[keys[i], "same-local-test-operator"] for i in range(1,4)]
        for page in pages:
            assert page.evaluate("""async ({manifest,world,sample,groups}) => {
              const m=new Uint8Array(manifest), codec=await loadStrataNetworkCodec("./a08-bridge.wasm");
              const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
              const unhex=s=>Uint8Array.from(s.match(/../g),v=>parseInt(v,16));
              const call=(op,r,data)=>a09Disk(op,r.map(String),data);
              const storage={
                inventory:(r,c,e)=>call("inventory",r,[c,e]),
                wants:(r,e)=>call("wants",r,e),
                exactFrame:async(r,e)=>{const s=await call("exact",r,e);return s==="missing"||s==="changed"?s:unhex(s);},
                durableBatch:(r,e)=>call("batch",r,e.map(x=>({id:x.id,digest:x.digest,frame:hex(x.frame)})))
              };
              window.receipts=[];window.syncStates=[];
              const ok=await StrataNetwork.connect({manifest:m,world,codec,
                endpoints:["http://127.0.0.1:8081","http://127.0.0.1:8082"],
                reviewE1:{identity:reviewIdentity,operatorGroups:new Map(groups),storage,
                  onReceipt:(peer,r)=>receipts.push({peer,operator:r.operator,group:r.group,entries:r.entries,signature:hex(r.signature),counter:String(r.counter)}),
                  onState:(peer,state)=>syncStates.push({peer,state})}});
              if(!ok||!StrataNetwork.submitPose(sample))throw Error(JSON.stringify(StrataNetwork.snapshot()));
              window.ticker=setInterval(()=>StrataNetwork.submitPose(sample),200);
              return true;
            }""", dict(manifest=m, world=WORLD, sample=sample, groups=groups))
        for page in pages:
            page.wait_for_function("StrataNetwork.snapshot().e1Peers===3", timeout=60000)
        provider = pages[0].evaluate("StrataNetwork.snapshot().registration")
        for i in range(1,4):
            assert pages[i].evaluate("id=>StrataNetwork.syncRegionForReview(id,[-1n,2n])", provider)
            pages[0].wait_for_function("n=>window.receipts.length===n", arg=i, timeout=30000)
        receipts = pages[0].evaluate("window.receipts")
        assert {r["group"] for r in receipts} == {g[1] for g in groups}
        for receipt in receipts:
            assert len(receipt["signature"]) == 128
            assert len(receipt["entries"]) == 1
            e = receipt["entries"][0]
            assert e["id"] == note["id"] and e["digest"] == digest
            assert e["persistence"] == 1 and e["view"] == 2
        # Each read invokes a fresh native process, loading actual committed bytes.
        hashes = []
        for i in range(4):
            assert native(i, "exact", [note["id"], digest]) == [frame.hex()]
            hashes.append(native(i,"inventory",["-","-"])[0].split()[0])
        assert len(set(hashes)) == 1
        # Local history stays intact even after all authenticated receipts.
        after = pages[0].evaluate("""async manifest=>{
          const {EventCodec,IndexedOutbox}=await import("./a09-outbox.mjs");
          const codec=await EventCodec.load("./a09-proof.wasm",new Uint8Array(manifest),[-1n,2n]);
          const q=await IndexedOutbox.open(codec,"a09-e1-review");
          const events=await q.pending();q.close();
          return events.map(n=>({id:n.id,frame:Array.from(n.frame),replicated:n.replicated}));
        }""", m)
        assert after == [note]
        (out/"rtc-e1.json").write_text(json.dumps({
            "scope":"loopback review; four contexts, three receiving keys, one configured local operator, not independent hosts",
            "world":WORLD,"id":note["id"],"frame_sha256":digest,"snapshot":hashes[0],
            "idb_reload_exact":True,"history_retained":True,"receipts":receipts,
            "browser_outbox_replicated":0
        },indent=2))
        pages[0].screenshot(path=str(out/"rtc-e1.png"))
        print("RTC E1 exact representative disk commit, verified signed receipts, reload and retained IDB history PASS",flush=True)
        for ctx in contexts:
            ctx.close()
        browser.close()
finally:
    for node in nodes:
        node.terminate()
        node.wait()
