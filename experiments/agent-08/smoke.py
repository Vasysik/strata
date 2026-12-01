"""Local integration test. Run cargo build --locked first; install playwright.
Does not simulate different networks, TURN or packet loss."""
import json
import subprocess
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parent
BIN = ROOT / "target/debug/strata-a08-spike"
WORLD = "921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e"
def launch(port):
    p = subprocess.Popen([str(BIN), str(port), WORLD])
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
            pass
        page.wait_for_timeout(250)
    raise AssertionError(page.locator("#status").inner_text())
def main():
    a=b=None
    try:
        a=launch(8081)
        b=launch(8082)
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            pages=[browser.new_context().new_page() for _ in range(3)]
            for page in pages:
                page.goto("http://127.0.0.1:8081")
                page.click("#start")
            for page in pages:
                print("initial",wait(page,lambda s:s["active"]==2 and s["authenticated"]==2))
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
            wait(pages[0],lambda s:s["active"]==1 and s["neighbors"]==1)
            browser.close()
    finally:
        for p in (a,b):
            if p is not None:
                p.terminate();p.wait()
if __name__=="__main__":
    main()
