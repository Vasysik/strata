"""Capture actual A02 renderer only, not A06 standalone gallery.
A02 must implement the documented review API; absent API is an explicit failure.
"""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    p.add_argument("atlas", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    expected = json.loads(a.atlas.read_text())
    a.out.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width":1280,"height":900})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(a.url)
        page.wait_for_function("""() => window.STRATA_A02?.ready &&
          window.STRATA_A02?.materialAtlas?.verified &&
          typeof window.STRATA_A02.setMaterialEnabled === "function" &&
          typeof window.STRATA_A02.freezeReviewCamera === "function" """)
        page.evaluate("window.STRATA_A02.freezeReviewCamera()")
        snapshot = """() => {
          const s=window.STRATA_A02,a=s.materialAtlas;
          return {world:a.world,building:a.building,parcel:a.parcel,source_hash:a.source_hash,
            albedo_sha256:a.albedo_sha256,roughness_sha256:a.roughness_sha256,
            mesh_hash:s.reviewMeshHash,camera:s.reviewCamera,triangles:s.triangles,
            backend:s.backend,enabled:a.enabled,frames:s.frames};
        }"""
        def capture(enabled, name):
            previous = page.evaluate("window.STRATA_A02.frames")
            page.evaluate("(enabled) => window.STRATA_A02.setMaterialEnabled(enabled)",enabled)
            page.wait_for_function("""([enabled,previous]) =>
                window.STRATA_A02.materialAtlas.enabled === enabled &&
                window.STRATA_A02.frames > previous + 1""",arg=[enabled,previous])
            result=page.evaluate(snapshot)
            for key in ("world","building","parcel","source_hash"):
                assert result[key]==expected[key], (key,result[key],expected[key])
            assert result["albedo_sha256"]==expected["albedo"]["sha256"]
            assert result["roughness_sha256"]==expected["roughness"]["sha256"]
            assert result["mesh_hash"] and result["camera"] and result["triangles"]>0
            page.locator("#view").screenshot(path=str(a.out/name))
            return result
        before=capture(False,"a02-before.png")
        after=capture(True,"a02-after.png")
        for key in ("mesh_hash","camera","triangles","source_hash","backend"):
            assert before[key]==after[key], ("comparison changed geometry/camera",key)
        with Image.open(a.out/"a02-before.png") as b, Image.open(a.out/"a02-after.png") as c:
            diff=ImageChops.difference(b.convert("RGB"),c.convert("RGB"))
            assert diff.getbbox(), "atlas did not change actual renderer pixels"
        assert not errors, errors
        (a.out/"comparison.json").write_text(json.dumps({"before":before,"after":after},indent=2))
        browser.close()


if __name__ == "__main__":
    main()
