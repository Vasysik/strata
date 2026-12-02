"""Diagnostic extension of frozen capture_a02.py: collect all actual pairs, retain every strict quality failure and nonzero final exit."""
import argparse
import json
import hashlib
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
from gpu_evidence import validate_gpu, batch_keys


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    p.add_argument("site",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    meta=json.loads((a.site/"material-atlas.json").read_text())
    review=json.loads((a.site/"review.json").read_text())
    build=json.loads((a.site/"review-build.json").read_text())
    assert all(hashlib.sha256((a.site/name).read_bytes()).hexdigest()==digest for name,digest in build["sha256"].items()),"staged package digest"
    a.out.mkdir(parents=True,exist_ok=False)
    if {v["name"] for v in review.get("interior_views",[])}!={"entry","stairs","apartment"}:
        raise ValueError("S1 comparison requires actual passed interior route viewpoints")
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
        chromium=browser.version
        page=browser.new_page(viewport={"width":1280,"height":900})
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto(a.url)
        page.wait_for_function("""() => window.STRATA_A06_REVIEW?.ready &&
          window.STRATA_A06_REVIEW.negativeIdentityChecks &&
          window.STRATA_A06_REVIEW.stats().frames > 2""")
        def capture(mode,name,camera):
            page.evaluate("(mode) => window.STRATA_A06_REVIEW.setMode(mode)",mode)
            previous=page.evaluate("window.STRATA_A06_REVIEW.stats().frames")
            page.wait_for_function("""previous => window.STRATA_A06_REVIEW.stats().frames > previous+2""",arg=previous)
            result=page.evaluate("""() => {const r=window.STRATA_A06_REVIEW;
                return {mode:r.mode,camera:r.camera,digests:r.digests[r.mode],stats:r.stats()};}""")
            result["audit"]=page.evaluate("window.STRATA_A06_REVIEW.audit()")
            validate_gpu(result["audit"],review,result["digests"])
            s=result["stats"]
            assert result["mode"]==mode and result["camera"]==camera
            assert s["ready"] and s["depthTest"]["passed"] and s["backend"]=="WebGL2"
            assert s["worldId"]==meta["world"]
            assert set(s["sourceHashes"])=={r["sourceHash"] for r in review["records"]}
            assert s["camera"]==list(map(str,camera["eyeCm"]))
            assert s["triangles"]>0 and s["gpuMeshBytes"]>0 and s["gpuAtlasBytes"]==416160
            assert not s["error"]
            page.locator("#view").screenshot(path=str(a.out/name))
            return result
        comparisons={}
        views=[dict(name="exterior",camera=review["camera"]),*review.get("interior_views",[])]
        for view in views:
            name,camera=view["name"],view["camera"]
            assert name in ("exterior","entry","stairs","apartment") and name not in comparisons
            page.evaluate("name => window.STRATA_A06_REVIEW.setView(name)",name)
            prefix="a02" if name=="exterior" else "a02-"+name
            before_name,after_name=prefix+"-before.png",prefix+"-after.png"
            before=capture("neutral",before_name,camera)
            after=capture("textured",after_name,camera)
            for key in ("worldId","sourceHashes","camera","triangles","gpuMeshBytes","backend"):
                assert before["stats"][key]==after["stats"][key],("comparison changed scene",key)
            assert before["camera"]==after["camera"]
            assert batch_keys(before["audit"]["gpu"]["batches"])==batch_keys(after["audit"]["gpu"]["batches"]), "actual GPU geometry changed"
            assert after["digests"]=={"albedo":meta["albedo"]["sha256"],"roughness":meta["roughness"]["sha256"]}
            assert before["digests"]!=after["digests"]
            with Image.open(a.out/before_name) as b, Image.open(a.out/after_name) as c:
                b,c=b.convert("RGB"),c.convert("RGB")
                assert b.size==c.size
                colors=[len(image.getcolors(maxcolors=1000000) or []) for image in (b,c)]
                changed=sum(v!=(0,0,0) for v in ImageChops.difference(b,c).getdata())
                fraction=changed/(b.width*b.height)
                quality_failures=[]
                if any(n<=8 for n in colors):quality_failures.append("blank/low-detail canvas: original >8 colors gate")
                if fraction<=.001:quality_failures.append("atlas did not materially change actual renderer pixels")
                # Histogram is evidence for manual legibility review, not proof
                # that a player can distinguish or traverse a particular door.
                histogram=c.convert("L").histogram()
                dark_fraction=sum(histogram[:40])/(c.width*c.height)
            comparisons[name]={"before":before,"after":after,"changed_pixel_fraction":fraction,
                               "dark_pixel_fraction":dark_fraction,"manual_legibility":"pending",
                               "gpu_readback":"PASS","colors_before":colors[0],"colors_after":colors[1],
                               "original_quality_gate":"FAIL" if quality_failures else "PASS",
                               "quality_failures":quality_failures,
                               "screenshots":{n:hashlib.sha256((a.out/n).read_bytes()).hexdigest() for n in (before_name,after_name)}}
            print(name,colors,fraction,quality_failures,flush=True)
            (a.out/"partial-comparison.json").write_text(json.dumps(comparisons,indent=2)+"\n")
        assert not errors,errors
        quality_ok=all(x["original_quality_gate"]=="PASS" for x in comparisons.values())
        (a.out/"comparison.json").write_text(json.dumps({
            "a02_sha":build["a02_sha"],"views":comparisons,
            "route_trace_sha256":review.get("route_trace_sha256"),
            "interior_review_captured":set(comparisons)=={"exterior","entry","stairs","apartment"},
            "manual_legibility":"pending", "actual_webgl2_readback":True,
            "chromium":chromium,"original_quality_gate":"PASS" if quality_ok else "FAIL",
            "scope":"diagnostic collection only; original thresholds unchanged; no S1 release claim"},indent=2)+"\n")
        browser.close()
        return 0 if quality_ok else 1


if __name__=="__main__":
    sys.exit(main())
