"""Run against the built Rust/WASM example; no mocked geometry or FPS."""
import argparse
import json
import platform
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8082/")
parser.add_argument("--chromium", default=None)
parser.add_argument("--gpu", action="store_true", help="Require actual WebGPU instead of fallback")
parser.add_argument("--software-webgpu", action="store_true", help="Enable Chromium software WebGPU (not hardware evidence)")
args = parser.parse_args()


def url(**params):
    parts = urlsplit(args.url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update(params)
    return urlunsplit(parts._replace(query=urlencode(query)))


out = Path("artifacts")
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    flags = ["--enable-unsafe-swiftshader"]
    if args.software_webgpu:
        flags += ["--enable-unsafe-webgpu", "--use-angle=swiftshader"]
    browser = p.chromium.launch(executable_path=args.chromium, args=flags)
    page = browser.new_page(viewport={"width": 1312, "height": 900}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    mode = "webgpu" if args.gpu else "webgl"
    page.goto(url(backend=mode))
    page.wait_for_function("STRATA_A02.ready && STRATA_A02.frames >= 3", timeout=30000)
    page.click("#pause")
    data = page.evaluate("STRATA_A02")
    assert data["backend"] == ("WebGPU" if args.gpu else "WebGL2"), data
    assert 0 < data["drawCalls"] <= data["totalChunks"] and data["triangles"] > 1000, data
    assert data["culledChunks"] > 0, data
    assert data["gpuMeshBytes"] <= 8_000_000, data
    assert data["depthTest"]["passed"], data
    assert page.locator("canvas").evaluate("(c) => getComputedStyle(c).imageRendering") == "pixelated"
    assert page.locator("canvas").evaluate("(c) => [c.width,c.height]") == [320,180]
    page.select_option("#resolution", "640")
    page.wait_for_function("document.querySelector('canvas').width === 640")
    assert page.locator("canvas").evaluate("(c) => c.height") == 360
    page.select_option("#resolution", "320")
    page.wait_for_function("document.querySelector('canvas').width === 320")
    page.click("#camera")
    page.wait_for_function("STRATA_A02.camera !== null")
    pos = page.evaluate("STRATA_A02.camera")
    page.keyboard.down("KeyW")
    page.wait_for_timeout(250)
    page.keyboard.up("KeyW")
    assert page.evaluate("STRATA_A02.camera")[2] < pos[2], "Free camera did not move"
    page.click("#camera")
    page.click("#reset")
    page.wait_for_timeout(250)
    name = "webgpu" if args.gpu else "webgl2"
    page.screenshot(path=str(out / (name + ".png")))
    page.locator("canvas").screenshot(path=str(out / (name + "-culled.png")))
    # Render same camera with no culling; compare exact visible pixels.
    baseline = browser.new_page(viewport={"width": 1312, "height": 900}, device_scale_factor=1)
    baseline.goto(url(backend=mode, cull="off"))
    baseline.wait_for_function("STRATA_A02.ready && STRATA_A02.frames >= 3", timeout=30000)
    baseline.click("#pause")
    baseline.click("#reset")
    baseline.wait_for_timeout(250)
    baseline.locator("canvas").screenshot(path=str(out / (name + "-unculled.png")))
    baseline_data = baseline.evaluate("STRATA_A02")
    assert baseline_data["drawCalls"] == baseline_data["totalChunks"], baseline_data
    baseline.close()
    # Inspect rendered screenshot pixels, not a hand-crafted reference image.
    from PIL import Image, ImageChops
    culled = Image.open(out / (name + "-culled.png")).convert("RGB")
    uncull = Image.open(out / (name + "-unculled.png")).convert("RGB")
    assert ImageChops.difference(culled, uncull).getbbox() is None, "Culling changed visible pixels"
    im = Image.open(out / ("webgpu.png" if args.gpu else "webgl2.png")).convert("RGB")
    box = page.locator("canvas").bounding_box()
    scene = im.crop((int(box["x"]),int(box["y"]),int(box["x"]+box["width"]),int(box["y"]+box["height"])))
    assert len(scene.getcolors(1000000) or []) >= 8, "Scene appears blank"
    # Short real frame sampling, NOT reference-route performance acceptance.
    page.click("#pause")
    start = page.evaluate("STRATA_A02.frames")
    page.wait_for_function("n => STRATA_A02.frames >= n + 60", arg=start, timeout=30000)
    data = page.evaluate("STRATA_A02")
    samples = data.pop("frameSamples")[-60:]
    def percentile(values, p):
        ordered = sorted(values)
        return ordered[int((len(ordered) - 1) * p)]
    data["frameSampleCount"] = len(samples)
    data["rafP50Ms"] = percentile([v[0] for v in samples], .50)
    data["rafP95Ms"] = percentile([v[0] for v in samples], .95)
    data["submitP95Ms"] = percentile([v[1] for v in samples], .95)
    data["cullPixelsIdentical"] = True
    data["unculledDrawCalls"] = baseline_data["drawCalls"]
    data["browser"] = browser.version
    data["host"] = platform.platform()
    data["processor"] = platform.processor()
    data["route"] = "30 s orbit, screenshot at t=0, smoke only; not a benchmark"
    data["softwareWebGPURequested"] = args.software_webgpu
    data["pageErrors"] = errors
    assert not errors, errors
    (out / ("webgpu.json" if args.gpu else "webgl2.json")).write_text(json.dumps(data, indent=2))
    if args.gpu:
        page.goto(url(**{"loss-test": "1"}))
        page.wait_for_function("STRATA_A02.ready && STRATA_A02.backend === 'WebGPU' && STRATA_A02_LOSE", timeout=30000)
        page.evaluate("STRATA_A02_LOSE()")
        page.wait_for_function("STRATA_A02.ready && STRATA_A02.backend === 'WebGL2'", timeout=30000)
        page.wait_for_function("STRATA_A02.depthTest.passed && STRATA_A02.frames >= 3")
        print("Actual WebGPU device.destroy() -> WebGL2 fallback passed")
    page.goto(url(backend="unsupported"))
    page.wait_for_function("STRATA_A02.error !== null")
    assert "unavailable" in page.locator("#status").inner_text().lower()
    browser.close()
print("A02 browser smoke passed")
