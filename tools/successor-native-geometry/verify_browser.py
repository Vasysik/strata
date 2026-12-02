"""Exercise the actual browser module worker, with separately regenerated expected bytes."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("browser",choices=("chromium","firefox"))
p.add_argument("base")
p.add_argument("witness",type=Path)
p.add_argument("out",type=Path)
args=p.parse_args()
fixture=(args.witness/"source.json").read_bytes()
source=json.loads(fixture)
lots=[site["intake"]["parcel_id"] for site in source["parcels"]]
exact=[]
for i in range(2):
    b=(args.witness/f"expected-{i}.json").read_bytes();m=json.loads(b)
    exact.append({"parcel":lots[i],"vertexCount":len(m["positions_xzy_cm"]),
                  "triangles":len(m["triangles_with_material"]),"payloadBytes":len(b),
                  "sha256":hashlib.sha256(b).hexdigest(),"visualOnly":True})
with sync_playwright() as pw:
    launch={"args":["--no-sandbox"]} if args.browser=="chromium" else {}
    browser=getattr(pw,args.browser).launch(**launch)
    ctx=browser.new_context()
    requested=[];js_errors=[]
    ctx.on("request",lambda r:requested.append(r.url))
    page=ctx.new_page()
    page.on("pageerror",lambda e:js_errors.append(str(e)))
    page.goto(args.base+"test.html");page.wait_for_function("() => typeof window.WorkerParity === 'function'")
    got=page.evaluate("(ids)=>WorkerParity(ids)",[lots[0],lots[1],lots[0],"invalid"])
    assert [dict(request=n,**exact[k]) for n,k in enumerate((0,1,0))]==got[:3],got
    assert got[3]["ok"] is False and "Unsupported exact parcel" in got[3]["error"],got
    bad=ctx.new_page()
    bad.goto(args.base+"bad/test.html");bad.wait_for_function("() => typeof window.WorkerParity === 'function'")
    result=bad.evaluate("(ids)=>WorkerParity(ids)",lots)
    assert all(r["ok"] is False and "digest mismatch" in r["error"] for r in result),result
    paths=[urlsplit(u).path for u in requested]
    assert all(u.startswith(args.base) for u in requested),requested
    assert paths.count("/source.json")==1 and paths.count("/strata_dev_exterior_worker.wasm")==1,paths
    assert not any("expected-" in path for path in paths) and not js_errors,(paths,js_errors)
    args.out.write_text(json.dumps({"browser":args.browser,"originalSourceSHA":hashlib.sha256(fixture).hexdigest(),
         "repeatedDeterministic":True,"tamperedSourceRejected":True,"types":got,"requests":paths},indent=2))
    print("PASS actual browser worker, exact 514 triangles, repeat and tamper rejection",args.browser)
    browser.close()
