"""Local integration test. Run cargo build --locked first; install playwright.
Does not simulate different networks, TURN or packet loss."""
import argparse
import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import subprocess
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parent
BIN = ROOT / "target/debug/strata-a08-spike"
WORLD = "921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e"
def launch(port, peer_port=None, key=None):
    env = os.environ.copy()
    env.pop("A08_FEDERATION_PORT", None)
    env.pop("A08_FEDERATION_KEY", None)
    if peer_port is not None:
        env.update(A08_FEDERATION_PORT=str(peer_port), A08_FEDERATION_KEY=key)
    p = subprocess.Popen([str(BIN), str(port), WORLD], env=env)
    try:
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=.2) as r:
                    if r.read() == b"ok":
                        return p
            except OSError:
                time.sleep(.1)
        raise RuntimeError("node not ready")
    except BaseException:
        p.terminate()
        p.wait()
        raise
def status(page):
    return json.loads(page.locator("#status").inner_text())
def wait(page, pred, timeout=40):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        try:
            s=status(page)
            if pred(s):
                return s
        except ValueError:
            raw=page.locator("#status").inner_text()
            if raw.startswith("Startup error:"):
                raise AssertionError(raw)
        page.wait_for_timeout(250)
    raise AssertionError(page.locator("#status").inner_text())
def crypto_preflight(browser):
    print("browser", browser.version, flush=True)
    page = browser.new_page()
    try:
        page.goto("http://127.0.0.1:8081")
        result = page.evaluate("""async () => {
          if (!isSecureContext || !crypto.subtle) throw Error("secure WebCrypto required");
          const a=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
          const b=await crypto.subtle.generateKey("Ed25519",false,["sign","verify"]);
          const challenge=crypto.getRandomValues(new Uint8Array(32));
          const sigA=await crypto.subtle.sign("Ed25519",a.privateKey,challenge);
          const sigB=await crypto.subtle.sign("Ed25519",b.privateKey,challenge);
          const pubA=await crypto.subtle.exportKey("raw",a.publicKey);
          const pubB=await crypto.subtle.exportKey("raw",b.publicKey);
          const importedA=await crypto.subtle.importKey("raw",pubA,"Ed25519",false,["verify"]);
          const importedB=await crypto.subtle.importKey("raw",pubB,"Ed25519",false,["verify"]);
          if(!await crypto.subtle.verify("Ed25519",importedA,sigA,challenge)||
             !await crypto.subtle.verify("Ed25519",importedB,sigB,challenge)||
             await crypto.subtle.verify("Ed25519",importedA,sigB,challenge))
            throw Error("Ed25519 positive/negative checks failed");
          return {keyBytes:pubA.byteLength,signatureBytes:sigA.byteLength,
                  privateExtractable:a.privateKey.extractable};
        }""")
        assert result == {"keyBytes": 32, "signatureBytes": 64, "privateExtractable": False}
        print("actual browser Ed25519 preflight PASS", result, flush=True)
    finally:
        page.close()


def dual_bootstrap():
    a=b=None
    try:
        a=launch(8081)
        b=launch(8082)
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            crypto_preflight(browser)
            pages=[browser.new_context().new_page() for _ in range(3)]
            for page in pages:
                page.on("pageerror", lambda e: print("PAGE ERROR",e,flush=True))
                page.on("console", lambda m: print("BROWSER",m.text,flush=True) if m.type=="error" else None)
                page.goto("http://127.0.0.1:8081")
                page.click("#start")
            for page in pages:
                print("initial",wait(page,lambda s:s["active"]==2 and s["authenticated"]==2 and len(s["metrics"]["rtc"])==2),flush=True)
            before=status(pages[1])["metrics"]["poses"]
            a.terminate();a.wait();a=None
            pages[0].keyboard.press("ArrowRight")
            for page in pages:
                print("bootstrap loss",wait(page,lambda s:s["active"]==2 and s["bootstrap"].get("http://127.0.0.1:8081") is False))
            wait(pages[1],lambda s:s["metrics"]["poses"]>before)
            # AOI handover and re-negotiation while A is down.
            for _ in range(25):
                pages[0].keyboard.press("ArrowRight")
            wait(pages[0],lambda s:s["neighbors"]==0 and s["connections"]==0)
            for _ in range(25):
                pages[0].keyboard.press("ArrowLeft")
            wait(pages[0],lambda s:s["active"]==2)
            a=launch(8081)
            wait(pages[0],lambda s:s["bootstrap"].get("http://127.0.0.1:8081") is True)
            pages[2].close()
            print("lease expiry",wait(pages[0],lambda s:s["active"]==1 and s["neighbors"]==1),flush=True)
            browser.close()
    finally:
        for p in (a,b):
            if p is not None:
                p.terminate();p.wait()

# Real local HTTP link fault injection. Only inter-node signaling/discovery
# is partitioned; not an Internet routing or TURN packet-loss test.
class LinkProxy:
    def __init__(self, port, target):
        self.open = True
        owner = self
        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *_):
                pass
            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 <= size <= 32768:
                    self.send_error(413)
                    return
                body = self.rfile.read(size)
                if not owner.open:
                    self.send_error(503)
                    return
                try:
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{target}{self.path}",
                        data=body, method="POST")
                    with urllib.request.urlopen(req, timeout=1) as response:
                        data = response.read(32769)
                        if len(data) > 32768:
                            raise ValueError("oversize")
                        self.send_response(response.status)
                        self.send_header("Content-Length", str(len(data)))
                        self.send_header("Connection", "close")
                        self.close_connection = True
                        self.end_headers()
                        self.wfile.write(data)
                except (OSError, ValueError):
                    self.send_error(503)
        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

def federation():
    a = b = ab = ba = None
    key = secrets.token_hex(32)
    try:
        ab = LinkProxy(8091, 8082)
        ba = LinkProxy(8092, 8081)
        a = launch(8081, 8091, key)
        b = launch(8082, 8092, key)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            pages = [browser.new_context().new_page() for _ in range(3)]
            for i, page in enumerate(pages):
                # Each browser registers with only its home node.
                home = 8081 if i < 2 else 8082
                page.goto(f"http://127.0.0.1:{home}")
                page.fill("#a", f"http://127.0.0.1:{home}")
                page.fill("#b", "http://127.0.0.1:8089")
                page.click("#start")
            initial = [wait(p, lambda s: s["active"] == 2 and
                            s["authenticated"] == 2 and len(s["metrics"]["rtc"]) == 2,
                            timeout=60) for p in pages]
            print("federation initial", json.dumps(initial), flush=True)
            ab.open = ba.open = False
            for i, p in enumerate(pages):
                expected = 1 if i < 2 else 0
                print("link partition", wait(p, lambda s: s["active"] == expected
                      and s["neighbors"] == expected, timeout=30), flush=True)
            ab.open = ba.open = True
            recovered = [wait(p, lambda s: s["active"] == 2 and
                              s["authenticated"] == 2 and len(s["metrics"]["rtc"]) == 2,
                              timeout=60) for p in pages]
            assert [s["id"] for s in initial] == [s["id"] for s in recovered]
            print("federation recovery", json.dumps(recovered), flush=True)
            evidence = Path(os.environ.get("A08_EVIDENCE_DIR", str(ROOT / "evidence")))
            evidence.mkdir(parents=True, exist_ok=True)
            pages[0].screenshot(path=str(evidence / "a08-federation.png"))
            (evidence / "a08-federation.json").write_text(json.dumps({
                "topology": "three Chromium contexts, two Rust processes, one host; HTTP link cut",
                "initial": initial, "recovered": recovered,
            }, indent=2))
            browser.close()
    finally:
        for p in (a, b):
            if p is not None:
                p.terminate()
                p.wait()
        for proxy in (ab, ba):
            if proxy is not None:
                proxy.close()

def turn_only():
    """Requires externally started local Compose; real selected relay pairs."""
    user = os.environ["TURN_USER"]
    password = os.environ["TURN_PASSWORD"]
    ice = json.dumps([{"urls": ["turn:127.0.0.1:3478?transport=udp"],
                       "username": user, "credential": password}])
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        crypto_preflight(browser)
        pages = [browser.new_context().new_page() for _ in range(3)]
        for page in pages:
            page.on("pageerror", lambda e: print("PAGE ERROR", e, flush=True))
            page.goto("http://127.0.0.1:8081")
            page.fill("#ice", ice)
            page.check("#relay")
            page.click("#start")
        states = [wait(page, lambda s: s["authenticated"] == 2 and
                       s["active"] == 2 and len(s["metrics"]["rtc"]) == 2 and
                       all(p["localType"] == "relay" and p["remoteType"] == "relay"
                           for p in s["metrics"]["rtc"]), timeout=60)
                  for page in pages]
        print("TURN-only verified selected pairs", json.dumps(states), flush=True)
        evidence = Path(os.environ.get("A08_EVIDENCE_DIR", str(ROOT / "evidence")))
        evidence.mkdir(parents=True, exist_ok=True)
        # Do not capture the credential textarea or retain credential values.
        for page in pages:
            page.fill("#ice", "[]")
        pages[0].screenshot(path=str(evidence / "a08-turn.png"))
        (evidence / "a08-turn.json").write_text(json.dumps(states, indent=2))
        browser.close()


def reject_bad_proof():
    """A real WebRTC peer signs the wrong challenge in a separate test context."""
    a = b = None
    try:
        a = launch(8081)
        b = launch(8082)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            good = browser.new_context().new_page()
            bad_context = browser.new_context()
            bad_context.add_init_script("""(() => {
              const sign = SubtleCrypto.prototype.sign;
              SubtleCrypto.prototype.sign = function(algorithm, key, data) {
                if (algorithm === "Ed25519") return Promise.resolve(new Uint8Array(64).buffer);
                return sign.call(this, algorithm, key, data);
              };
            })()""")
            bad = bad_context.new_page()
            for page in (good, bad):
                page.goto("http://127.0.0.1:8081")
                page.click("#start")
            state = wait(good, lambda s: s["metrics"]["rejected"] > 0 and
                         "bad signature" in s["error"], timeout=45)
            assert state["authenticated"] == 0 and state["active"] == 0
            print("invalid Ed25519 proof rejected", state, flush=True)
            browser.close()
    finally:
        for p in (a, b):
            if p is not None:
                p.terminate()
                p.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--turn", action="store_true")
    args = parser.parse_args()
    if args.turn:
        turn_only()
    else:
        dual_bootstrap()
        federation()
        reject_bad_proof()
