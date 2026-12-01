import json,sys,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image
url,site,out=sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3])
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(args=["--enable-unsafe-swiftshader","--use-angle=swiftshader"])
    page=browser.new_page(viewport={"width":1280,"height":920},device_scale_factor=1)
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto(url+"/review.html")
    page.wait_for_function("document.documentElement.dataset.ready==='true'||document.documentElement.dataset.ready==='error'",timeout=90000)
    assert page.evaluate("document.documentElement.dataset.ready")=="true", (page.locator("#status").inner_text(),errors)
    audit=page.evaluate("STRATA_004.audit")
    (out/"gpu-audit.json").write_text(json.dumps(audit,indent=2))
    (out/"renderer-sources.json").write_text(json.dumps(audit["sourceCatalog"],indent=2))
    (out/"actual-browser-route.csv").write_text(page.evaluate("STRATA_004.routeCsv"))
    results=[]
    for name in ["facade","entry","stairs","apartment","window-candidate"]:
        result=page.evaluate("name=>STRATA_004.capture(name)",name)
        page.locator("canvas").screenshot(path=str(out/(name+".png")))
        im=Image.open(out/(name+".png")).convert("RGB")
        result["imageColors"]=len(im.getcolors(1000000) or [])
        result["imageSha256"]=hashlib.sha256((out/(name+".png")).read_bytes()).hexdigest()
        assert result["imageColors"]>3,(name,result)
        results.append(result)
    (out/"views.json").write_text(json.dumps(dict(scope="Actual 004 WebGL2 software rendering, actual A07 browser route snapshots; inspection yaw/pitch only; window visibility needs visual review",browser=browser.version,views=results,route=page.evaluate("STRATA_004.route"),errors=errors),indent=2))
    assert not errors,errors
    browser.close()
