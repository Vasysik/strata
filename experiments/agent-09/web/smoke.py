"""Real Chromium/Firefox offline queue smoke; run after build-web.sh."""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("site", type=Path)
p.add_argument("evidence", type=Path)
p.add_argument("engine", choices=["chromium", "firefox"])
a = p.parse_args()
a.evidence.mkdir(parents=True, exist_ok=True)
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(a.site.resolve())))
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
errors = []
try:
    with sync_playwright() as pw:
        browser = getattr(pw, a.engine).launch()
        ctx = browser.new_context()
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_function("window.a09 !== undefined && !document.querySelector('#save').disabled")
        page.locator("#note").fill("offline first")
        page.locator("#save").click()
        page.wait_for_function("JSON.parse(document.querySelector('#state').textContent).pending === 1")
        before = page.evaluate("async () => (await a09.queue.pending()).map(e => ({id:e.id,frame:Array.from(e.frame),state:e.state,replicated:e.replicated}))")
        page.reload()
        page.wait_for_function("window.a09 !== undefined && !document.querySelector('#save').disabled")
        after = page.evaluate("async () => (await a09.queue.pending()).map(e => ({id:e.id,frame:Array.from(e.frame),state:e.state,replicated:e.replicated}))")
        assert before == after and after[0]["state"] == "pending" and after[0]["replicated"] == 0
        # Concurrent tabs share one origin, region, identity and transaction lock.
        second = ctx.new_page()
        second.goto(url)
        second.wait_for_function("window.a09 !== undefined && !document.querySelector('#save').disabled")
        page.evaluate("() => { window.write = a09.queue.appendNote([-1n,20n,800000n], 'tab one'); }")
        second.evaluate("() => { window.write = a09.queue.appendNote([-1n,20n,800000n], 'tab two'); }")
        page.evaluate("async () => { await window.write; }")
        second.evaluate("async () => { await window.write; }")
        counters = page.evaluate("async () => (await a09.queue.pending()).map(e => String(a09.codec.verify(e.frame).counter))")
        assert counters == ["1", "2", "3"]
        rejected = page.evaluate("""async () => {
          const frame = (await a09.queue.pending())[0].frame;
          frame[frame.length - 1] ^= 1;
          try { a09.codec.verify(frame); return false; } catch { return true; }
        }""")
        assert rejected
        proof_ok = page.evaluate("""() => {
          const codec = a09.codec;
          const seed = crypto.getRandomValues(new Uint8Array(32));
          const author = codec.publicKey(seed);
          const verifier = codec.publicKey(crypto.getRandomValues(new Uint8Array(32)));
          const proof = new Uint8Array(188);
          const prefix = new TextEncoder().encode('STRATA/session-proof/C1' + String.fromCharCode(0));
          proof.set(prefix);
          proof.set(codec.world, 24);
          proof.set([1,0,0,0], 56);
          proof.set(author, 60);
          proof.set(verifier, 92);
          proof.set(crypto.getRandomValues(new Uint8Array(64)), 124);
          const signature = codec.signSessionProof(seed, proof);
          seed.fill(0);
          const accepted = codec.verifySessionProof(author, proof, signature);
          proof[187] ^= 1;
          return accepted && !codec.verifySessionProof(author, proof, signature);
        }""")
        assert proof_ok
        assert not errors, errors
        page.reload()
        page.wait_for_function("window.a09 !== undefined && !document.querySelector('#save').disabled")
        page.screenshot(path=str(a.evidence / f"a09-{a.engine}.png"))
        (a.evidence / f"a09-{a.engine}.json").write_text(json.dumps({
            "reload_exact_bytes": True, "counters": counters,
            "tampered_signature_rejected": rejected, "wasm_session_proof": proof_ok, "replicated": 0
        }, indent=2))
        ctx.close()
        browser.close()
finally:
    server.shutdown()
    server.server_close()
