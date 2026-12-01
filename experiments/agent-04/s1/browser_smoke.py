"""Real generated atlas browser acceptance; no fixture substitutes."""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(sys.argv[1]).resolve()
graph = json.loads((root / "history.json").read_text())
assert graph["schema"] == "a04-s1-v2"
out = root / "screenshots"
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    for engine in ("chromium", "firefox"):
        browser = getattr(pw, engine).launch()
        page = browser.new_page(viewport={"width": 1280, "height": 950})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto((root / "index.html").as_uri())
        assert page.locator("#eras button").count() == 7
        page.locator('[data-epoch="0"]').click()
        assert "Nature" in page.locator("#era-label").inner_text()
        assert page.locator("#parcel option").count() == 1
        page.screenshot(path=str(out / f"{engine}-nature.png"))
        final_panel = next(p for p in graph["epochs"][6]["parcels"] if p["id"] == graph["selected_parcel"])
        birth = final_panel["birth_epoch"]
        page.locator(f'[data-epoch="{birth}"]').click()
        panel = next(p for p in graph["epochs"][birth]["parcels"] if p["id"] == final_panel["id"])
        page.locator("#parcel").select_option(panel["id"])
        assert "Nine-storey panel" in page.locator("#details").inner_text()
        assert page.locator("#events li").count() >= 1
        page.screenshot(path=str(out / f"{engine}-growth.png"))
        page.locator("#s1-parcel").click()
        assert page.locator("#parcel").input_value() == graph["selected_parcel"]
        assert graph["selected_history"] in page.locator("#details").inner_text()
        assert "abandoned" in page.locator("#details").inner_text()
        assert page.locator("#events li").count() >= 2
        page.locator("#east").click()
        assert page.locator("#east").get_attribute("aria-pressed") == "true"
        assert not errors, errors
        page.screenshot(path=str(out / f"{engine}-decline.png"))
        browser.close()
print("Actual generated atlas: Chromium and Firefox timeline, parcel lineage and region toggle passed")
