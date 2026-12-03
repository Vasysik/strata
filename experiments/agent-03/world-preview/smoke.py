import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

url, destination = sys.argv[1:]
out = Path(destination)
out.mkdir(parents=True,exist_ok=True)
results = {}
with sync_playwright() as p:
    for name in ("chromium","firefox"):
        options = {"headless":True}
        if name == "chromium" and os.getenv("SYSTEM_CHROMIUM"):
            options["executable_path"] = os.environ["SYSTEM_CHROMIUM"]
        browser = getattr(p,name).launch(**options)
        page = browser.new_page(viewport={"width":1440,"height":1050},device_scale_factor=1)
        errors = []
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
        page.goto(url,wait_until="load")
        page.wait_for_function("window.preview && window.preview.snapshot().summary.tiles === 6400")
        def snap():
            return page.evaluate("window.preview.snapshot()")
        start = snap()
        assert start["world"]=="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
        assert start["parcel"]=="4c05bcfe25fc2d96d9c7df8951ca3a93cdcf20c0ff5d036ebb276358325c54c7"
        assert start["summary"]["queries"]==512 and start["summary"]["verified_receipt"]==240
        assert start["vertex"][1]-start["vertex"][0]==13
        page.screenshot(path=str(out/f"{name}-natural.png"),full_page=True)
        for layer in ("water","resource","suitability"):
            page.locator(f'[data-layer="{layer}"]').click()
            assert snap()["layer"]==layer
            page.screenshot(path=str(out/f"{name}-{layer}.png"),full_page=True)
        page.locator('[data-surface="1"]').click()
        page.locator('[data-layer="height"]').click()
        assert snap()["surface"]==1
        page.locator("#parcel").click()
        assert snap()["zoom"]==20 and snap()["vertex"][1]-snap()["vertex"][0]==13
        page.screenshot(path=str(out/f"{name}-engineered-parcel.png"),full_page=True)
        page.locator('[data-layer="delta"]').click()
        assert snap()["layer"]=="delta"
        assert page.evaluate("window.preview.readVertexPixel(449,174)") == [248,174,70]
        assert page.evaluate("window.preview.readVertexPixel(448,174)") == [44,53,49]
        page.screenshot(path=str(out/f"{name}-delta.png"),full_page=True)
        before=snap()
        box=page.locator("#map").bounding_box()
        page.mouse.move(box["x"]+box["width"]/2,box["y"]+box["height"]/2)
        page.mouse.down()
        page.mouse.move(box["x"]+box["width"]/2-55,box["y"]+box["height"]/2-25,steps=5)
        page.mouse.up()
        assert snap()["ox"]>before["ox"] and snap()["oz"]>before["oz"]
        page.locator("#map").click(position={"x":90,"y":100})
        assert snap()["px"]!=before["px"] or snap()["pz"]!=before["pz"]
        page.locator("#route").click()
        assert not snap()["route"]
        page.locator("#fit").click()
        assert snap()["zoom"]==1 and snap()["ox"]==0 and snap()["oz"]==0
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(out/f"{name}-mobile.png"),full_page=True)
        assert not errors, errors
        results[name]={"version":browser.version,"identity":start["world"],"queries":512,"tiles":6400,"interactions":"PASS","console_errors":errors,"delta":start["delta"]}
        browser.close()
(out/"browser-results.json").write_text(json.dumps(results,indent=2)+"\n")
print(json.dumps(results,indent=2))
