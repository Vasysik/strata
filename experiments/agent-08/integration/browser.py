"""Run after stage.py and cargo build --locked in agent-08.
Actual WebRTC and Rust/WASM codecs; no fake durable storage/receipt.
Only the WASM static asset is served from the staged build via Playwright route.
"""
import argparse
import json
import pathlib
import sys
import time
import secrets
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smoke import launch, WORLD, LinkProxy  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("stage", type=pathlib.Path)
p.add_argument("--a09-proof", action="store_true", help="force real A09 WASM Ed25519 session proof")
args = p.parse_args()
stage = args.stage.resolve()
wasm = stage / "target/wasm32-unknown-unknown/release/strata_a08_canonical_bridge.wasm"
manifest = list(bytes.fromhex((stage / "manifest.hex").read_text().strip()))
sample = json.loads((stage / "a07-pose.json").read_text())
event = list((stage / "event.stse").read_bytes())
expected_id = "5dadcfc6337fbdc04c0a3a9fd67e7e9dcfdbff7bf8ca79fbf953f86c45a6158f"
a = b = ab = ba = None

def wait(page, pred, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        state = page.evaluate("""() => {
          const s=StrataNetwork.snapshot();
          return {online:s.online, authenticated:s.authenticated||0,
            peers:s.peers.map(p=>({id:p.id,session:p.session,author:p.author})),
            error:s.error||s.status, events:window.receivedEvents||[]};
        }""")
        if pred(state):
            return state
        page.wait_for_timeout(200)
    raise AssertionError(state)

try:
    key = secrets.token_hex(32)
    ab = LinkProxy(8091, 8082)
    ba = LinkProxy(8092, 8081)
    a = launch(8081, 8091, key)
    b = launch(8082, 8092, key)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        pages = [browser.new_context().new_page() for _ in range(3)]
        for i, page in enumerate(pages):
            home = 8081 if i < 2 else 8082
            page.on("pageerror", lambda e: print("PAGE ERROR", e, flush=True))
            page.route("**/a08-bridge.wasm", lambda route: route.fulfill(
                path=str(wasm), content_type="application/wasm"))
            page.route("**/a09-proof.wasm", lambda route: route.fulfill(
                path=str(stage / "a09-proof.wasm"), content_type="application/wasm"))
            page.route("**/a09-outbox.mjs", lambda route: route.fulfill(
                path=str(stage / "a09-outbox.mjs"), content_type="text/javascript"))
            page.goto(f"http://127.0.0.1:{home}")
            page.add_script_tag(path=str(ROOT / "web/codec.js"))
            result = page.evaluate("""async ({manifest,world,sample,event,expected,home,forceProof})=>{
              const m=new Uint8Array(manifest);
              const codec=await loadStrataNetworkCodec("./a08-bridge.wasm");
              const signed=new Uint8Array(event);
              if(codec.worldId(m)!==world || codec.verifyEvent(m,signed)!==expected)
                throw Error("A01/A09 fixture mismatch");
              const invalid=signed.slice();invalid[invalid.length-1]^=1;
              if(codec.verifyEvent(m,invalid)!==null)throw Error("bad signature accepted");
              window.receivedEvents=[];
              const proofCodec=forceProof?await (await import("./a09-outbox.mjs")).EventCodec.load("./a09-proof.wasm",m,[0n,0n]):null;
              const ok=await StrataNetwork.connect({manifest:m,world,codec,proofCodec,forceWasmProof:forceProof,
                endpoints:[`http://127.0.0.1:${home}`,"http://127.0.0.1:8089"],
                onEvent:(bytes,id)=>receivedEvents.push({id,len:bytes.length})});
              if(!ok)throw Error(JSON.stringify(StrataNetwork.snapshot()));
              if(!StrataNetwork.submitPose(sample))throw Error("A07 pose rejected");
              // Re-submit the same real diagnostic A07 sample, not simulated motion.
              window.a08Ticker=setInterval(()=>StrataNetwork.submitPose(sample),200);
              return true;
            }""", {"manifest": manifest, "world": WORLD, "sample": sample,
                   "event": event, "expected": expected_id, "home": home, "forceProof": args.a09_proof})
            assert result
            assert page.evaluate("()=>StrataNetwork.snapshot().proofProvider") == ("a09-wasm" if args.a09_proof else "webcrypto")
        initial = [wait(page, lambda s: s["authenticated"] == 2 and
                        len(s["peers"]) == 2) for page in pages]
        print("canonical pose and C1 authentication", json.dumps(initial), flush=True)
        target = pages[2]
        target_id = target.evaluate("()=>StrataNetwork.snapshot().registration")
        def transfer(expected_count):
            sent = pages[0].evaluate("""({id,event})=>
              StrataNetwork.sendEvent(id,new Uint8Array(event))""",
              {"id": target_id, "event": event})
            assert sent
            received = wait(target, lambda s: sum(
                x["id"] == expected_id and x["len"] == len(event)
                for x in s["events"]) >= expected_count)
            print("signed A09 STSE verified over federated RTC; no durable receipt",
                  json.dumps(received), flush=True)
        transfer(1)
        # Cut only discovery/signaling between live nodes, not physical Internet.
        ab.open = ba.open = False
        for i, page in enumerate(pages):
            expected = 1 if i < 2 else 0
            wait(page, lambda s: s["authenticated"] == expected and
                 len(s["peers"]) == expected, timeout=30)
        ab.open = ba.open = True
        recovered = [wait(page, lambda s: s["authenticated"] == 2 and
                          len(s["peers"]) == 2) for page in pages]
        assert target.evaluate("()=>StrataNetwork.snapshot().registration") == target_id
        old_nonce = next(x["session"] for x in initial[0]["peers"] if x["id"] == target_id)
        new_nonce = next(x["session"] for x in recovered[0]["peers"] if x["id"] == target_id)
        assert old_nonce != new_nonce
        transfer(2)
        browser.close()
finally:
    for proc in (a, b):
        if proc is not None:
            proc.terminate()
            proc.wait()
    for proxy in (ab, ba):
        if proxy is not None:
            proxy.close()
