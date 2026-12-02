"""Run the same actual 004 window traversal in a real browser WASM runtime."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("url")
parser.add_argument("building", type=Path)
parser.add_argument("catalog", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--browser", choices=["chromium", "firefox"], default="chromium")
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
data = [
    json.loads((args.building / "physics-scene.json").read_text()),
    json.loads(args.catalog.read_text()),
    json.loads((args.building / "route.json").read_text()),
]
with sync_playwright() as pw:
    browser = getattr(pw, args.browser).launch()
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Static module origin; no separate renderer/preview created.
    page.goto(args.url.rstrip("/") + "/district-regression.mjs")
    result = page.evaluate(
        """async ([scene,catalog,route])=>{
          const m=await import('./district-regression.mjs');
          const wasm=await (await fetch('./strata_a07_controller.wasm')).arrayBuffer();
          const unit=await m.runUnitStreaming(wasm);
          const accepted=await (await fetch('./accepted-004.wasm')).arrayBuffer();
          const r=await m.runActualRegression(scene,catalog,route,wasm,accepted);
          return {csv:r.csv,result:{...r.result,unit},timings:r.timings};
        }""",
        data,
    )
    assert not errors, errors
    (args.output / "route.csv").write_text(result["csv"])
    (args.output / "result.json").write_text(json.dumps(result["result"], indent=2) + "\n")
    (args.output / "timings.json").write_text(json.dumps(result["timings"], indent=2) + "\n")
    browser.close()
