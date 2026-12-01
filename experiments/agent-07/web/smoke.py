"""Real Chromium WASM diagnostic capture; no 3D or building acceptance."""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

url, destination = sys.argv[1:3]
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1000, "height": 760})
    page.goto(url)
    page.wait_for_function("document.querySelector('#status').textContent.includes('Rust/WASM active')")
    page.bring_to_front()
    page.click("h1")
    page.wait_for_function("JSON.parse(document.querySelector('#pose').textContent).tick > 0")
    read = lambda: json.loads(page.locator("#pose").inner_text())
    before = read()
    page.keyboard.down("KeyW")
    page.wait_for_function("(x) => JSON.parse(document.querySelector('#pose').textContent).feet[0] > x + 0.3", arg=before["feet"][0])
    page.keyboard.up("KeyW")
    after = read()
    assert after["tick"] > before["tick"]
    assert after["feet"][0] > before["feet"][0] + 0.3
    page.screenshot(path=destination)
    Path(destination).with_suffix(".json").write_text(json.dumps({"before":before,"after":after}, indent=2))
    # Exercise the external AS07 API in the same actual Chromium run.
    # This is explicitly synthetic ABI evidence, not the shared S1 route.
    external = page.evaluate("""async () => {
        const { runSceneSmoke } = await import('./scene-smoke-browser.mjs');
        return await runSceneSmoke();
    }""")
    Path(destination).with_suffix(".as07.json").write_text(json.dumps(external, indent=2))
    browser.close()
