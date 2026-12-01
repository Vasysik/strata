"""Run A07's real WASM route in Chromium with actual staged producer inputs.

No renderer in this harness: renderer catalog must be the independently
verified A02/A10 GPU catalog. A10's composed browser route remains separate.
Usage: python web/s1-browser-route.py URL scene.json renderer-sources.json route.json out
URL is the served A07 package directory containing scene.mjs and its WASM.
"""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

url, scene_path, catalog_path, route_path, output = sys.argv[1:6]
scene, catalog, checkpoints = [
    json.loads(Path(path).read_text()) for path in (scene_path, catalog_path, route_path)
]
out = Path(output)
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(url.rstrip("/") + "/scene.mjs")
    result = page.evaluate("""async ({scene, catalog, checkpoints}) => {
        const {createScenePhysics, walkRoute} = await import('./scene.mjs');
        const sim = await createScenePhysics();
        sim.load(scene, catalog);
        const result = walkRoute(sim, scene.origin, checkpoints);
        return JSON.parse(JSON.stringify(result, (_,v) => typeof v === "bigint" ? String(v) : v));
    }""", {"scene": scene, "catalog": catalog, "checkpoints": checkpoints})
    browser.close()
(out / "a07-s1-route.csv").write_text(result.pop("csv"))
result.update(worldId=scene["worldId"], sourceHash=scene["plan"]["sourceHash"],
              tileHashes=[t["sourceHash"] for t in scene["tiles"]], runtime="chromium-wasm")
(out / "a07-s1-result.json").write_text(json.dumps(result, indent=2))
if not result["ok"]:
    raise SystemExit(result["reason"])
