"""Actual E1 over RTC + native A09 disk transactions on one local runner.
Playwright exposes only the typed storage calls to the test page. This is a
test adapter, not production storage RPC or an independent operator service.
"""
import argparse
import hashlib
import json
import os
import pathlib
import secrets
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smoke import launch, WORLD, LinkProxy, crypto_preflight

parser = argparse.ArgumentParser()
parser.add_argument("stage", type=pathlib.Path)
stage = parser.parse_args().stage.resolve()
manifest_path = stage / "manifest.hex"
manifest = list(bytes.fromhex(manifest_path.read_text().strip()))
sample = json.loads((stage / "a07-pose.json").read_text())
fixture = (stage / "event.stse").read_bytes()
alternate = (stage / "alternate.stse").read_bytes()
event_id = "5dadcfc6337fbdc04c0a3a9fd67e7e9dcfdbff7bf8ca79fbf953f86c45a6158f"
digest = hashlib.sha256(fixture).hexdigest()
alt_digest = hashlib.sha256(alternate).hexdigest()
region = ["-1", "2"]
exe = stage / "target/debug/e1-storage"
wasm = stage / "target/wasm32-unknown-unknown/release/strata_a08_canonical_bridge.wasm"

def storage(index, op, r, *args):
    assert r == region
    file = stage / f"rtc-e1-{index}.snapshot"
    def call(command, fields=(), rows=""):
        result = subprocess.run(
            [str(exe), str(file), str(manifest_path), *r, command, *fields],
            input=rows, text=True, capture_output=True, timeout=10, check=True)
        return result.stdout.strip().splitlines()
    def pairs(rows):
        return [dict(zip(("id", "digest"), row.split())) for row in rows]
    if op == "inventory":
        cursor, expected = args
        head, *rows = call(op, [cursor or "-", expected or "-"])
        snapshot, more, restart = head.split()
        return dict(snapshot=snapshot, more=more == "1", restart=restart == "1",
                    entries=pairs(rows))
    if op == "wants":
        return pairs(call(op, rows="\n".join(e["id"]+" "+e["digest"] for e in args[0])))
    if op == "exact":
        e = args[0]
        value, = call(op, [e["id"], e["digest"]])
        return value
    if op == "batch":
        rows = "\n".join(e["id"]+" "+e["digest"]+" "+e["frame"] for e in args[0])
        return [dict(zip(("id", "digest", "evidence", "status"), row.split()))
                for row in call(op, rows=rows)]
    raise ValueError(op)

def wait(page, pred, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        s = page.evaluate("""() => {
          const s=StrataNetwork.snapshot();
          return {id:s.registration, authenticated:s.authenticated||0,
            e1Peers:s.e1Peers||0, error:s.error||s.status,
            peers:s.peers.map(p=>({id:p.id,author:p.author,session:p.session})),
            receipts:window.receipts||[],states:window.states||[],metrics:s.metrics};
        }""")
        if pred(s):
            return s
        page.wait_for_timeout(200)
    raise AssertionError(s)

def seed(index, frame, dg):
    result = storage(index, "batch", region, [{"id": event_id, "digest": dg,
                                               "frame": frame.hex()}])
    assert result[0]["evidence"] == "persisted", result

a = b = ab = ba = None
try:
    seed(0, fixture, digest)
    seed(2, alternate, alt_digest)
    key = secrets.token_hex(32)
    ab, ba = LinkProxy(8091, 8082), LinkProxy(8092, 8081)
    a, b = launch(8081, 8091, key), launch(8082, 8092, key)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        crypto_preflight(browser)
        pages = [browser.new_context().new_page() for _ in range(3)]
        keys = []
        for i, page in enumerate(pages):
            home = 8081 if i < 2 else 8082
            page.on("pageerror", lambda e: print("PAGE ERROR", e, flush=True))
            page.route("**/a08-bridge.wasm", lambda route: route.fulfill(
                path=str(wasm), content_type="application/wasm"))
            page.expose_function("a09Storage", lambda op, r, *args, index=i:
                                 storage(index, op, r, *args))
            page.goto(f"http://127.0.0.1:{home}")
            page.add_script_tag(path=str(ROOT / "web/codec.js"))
            keys.append(page.evaluate("""async () => {
              window.reviewIdentity=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
              return Array.from(new Uint8Array(await crypto.subtle.exportKey("raw",reviewIdentity.publicKey)),
                b=>b.toString(16).padStart(2,"0")).join("");
            }"""))
        for i, page in enumerate(pages):
            home = 8081 if i < 2 else 8082
            assert page.evaluate("""async ({manifest,world,sample,home,keys})=>{
              const m=new Uint8Array(manifest),codec=await loadStrataNetworkCodec("./a08-bridge.wasm");
              const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
              const unhex=s=>Uint8Array.from(s.match(/../g),v=>parseInt(v,16));
              const call=(op,r,...args)=>a09Storage(op,r.map(String),...args);
              const storage={
                inventory:(r,c,s)=>call("inventory",r,c,s),
                wants:(r,e)=>call("wants",r,e),
                exactFrame:async(r,e)=>{const s=await call("exact",r,e);
                  return s==="missing"||s==="changed"?s:unhex(s);},
                durableBatch:(r,e)=>call("batch",r,e.map(v=>({id:v.id,digest:v.digest,frame:hex(v.frame)})))
              };
              window.receipts=[];window.states=[];
              const ok=await StrataNetwork.connect({manifest:m,world,codec,
                endpoints:[`http://127.0.0.1:${home}`,"http://127.0.0.1:8089"],
                reviewE1:{identity:reviewIdentity,storage,
                  operatorGroups:new Map(keys.map(k=>[k,"same-local-test-operator"])),
                  onReceipt:(peer,r)=>receipts.push({peer,operator:r.operator,group:r.group,
                    counter:String(r.counter),round:r.round,entries:r.entries}),
                  onState:(peer,state)=>states.push({peer,state})}});
              if(!ok||!StrataNetwork.submitPose(sample))throw Error("connect/pose failed");
              setInterval(()=>StrataNetwork.submitPose(sample),200);
              return true;
            }""", dict(manifest=manifest, world=WORLD, sample=sample, home=home, keys=keys))
        initial = [wait(p, lambda s: s["authenticated"] == 2 and
                         s["e1Peers"] == 2 and len(s["peers"]) == 2) for p in pages]
        print("E1 authenticated topology", json.dumps(initial), flush=True)
        provider = initial[0]["id"]
        assert pages[2].evaluate("(id)=>StrataNetwork.syncRegionForReview(id,[-1n,2n])", provider)
        first = wait(pages[0], lambda s: len(s["receipts"]) == 1)
        rec = first["receipts"][0]
        assert rec["operator"] == keys[2] and rec["group"] == "same-local-test-operator"
        assert rec["entries"] == [{"id": event_id, "digest": digest,
                                  "persistence": 1, "view": 2, "reason": 0}], rec
        assert storage(2, "exact", region, {"id":event_id, "digest":digest}) == fixture.hex()
        assert storage(2, "exact", region, {"id":event_id, "digest":alt_digest}) == "changed"
        ab.open = ba.open = False
        for i, page in enumerate(pages):
            expected = 1 if i < 2 else 0
            wait(page, lambda s: s["authenticated"] == expected and len(s["peers"]) == expected, 30)
        ab.open = ba.open = True
        recovered = [wait(p, lambda s: s["authenticated"] == 2 and s["e1Peers"] == 2
                          and len(s["peers"]) == 2) for p in pages]
        assert [s["id"] for s in initial] == [s["id"] for s in recovered]
        remote = initial[2]["id"]
        assert next(p["session"] for p in initial[0]["peers"] if p["id"]==remote) != next(
            p["session"] for p in recovered[0]["peers"] if p["id"]==remote)
        # New cross-node pull after partition: empty local replica 1 pulls from replica 2.
        assert pages[1].evaluate("(id)=>StrataNetwork.syncRegionForReview(id,[-1n,2n])", remote)
        second = wait(pages[2], lambda s: len(s["receipts"]) == 1)
        assert second["receipts"][0]["operator"] == keys[1]
        assert second["receipts"][0]["entries"][0]["digest"] == digest
        assert second["receipts"][0]["entries"][0]["persistence"] == 1
        snapshots = [storage(i,"inventory",region,None,None)["snapshot"] for i in range(3)]
        assert len(set(snapshots)) == 1
        output = pathlib.Path(os.environ.get("A08_EVIDENCE_DIR", str(ROOT / "evidence")))
        output.mkdir(parents=True, exist_ok=True)
        pages[0].screenshot(path=str(output / "a08-e1.png"))
        (output / "a08-e1.json").write_text(json.dumps(dict(
            topology="three contexts, two Rust processes, one physical test operator",
            initial=initial, recovered=recovered, first=rec, second=second["receipts"][0],
            snapshots=snapshots), indent=2))
        print("E1 RTC canonical variant, authenticated receipts, partition/reconnect PASS", flush=True)
        browser.close()
finally:
    for proc in (a,b):
        if proc is not None:
            proc.terminate()
            proc.wait()
    for proxy in (ab,ba):
        if proxy is not None:
            proxy.close()
