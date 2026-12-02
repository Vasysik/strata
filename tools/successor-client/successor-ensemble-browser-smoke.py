"""AGC3 actual shared S1 UI: first-person core traverse and separate real typed approaches."""
import argparse
import json
import math
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

TOWER="6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f"
CIVIC="4222fff6559427a60d6bcbad726c880cb27f2edbae7ef89abcd055ca4210a096"

def run(args):
    url=urlsplit(args.url)
    assert url.scheme=="http" and url.hostname in ("127.0.0.1","localhost") and not url.query
    origin=f"{url.scheme}://{url.netloc}/"
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        opts=({"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]}
              if args.browser=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}})
        browser=getattr(pw,args.browser).launch(**opts)
        results={};failed={}
        try:
            for name in ("core","tower","civic"):
                context=browser.new_context(viewport={"width":1280,"height":800})
                page=context.new_page()
                errors,requests,bad=[],[],[]
                page.on("pageerror",lambda e: errors.append(str(e)))
                page.on("request",lambda r:requests.append(r.url))
                page.on("response",lambda r:bad.append([r.status,r.url]) if r.status>=400 else None)
                def save(n,v):(out/f"{name}-{n}.json").write_text(json.dumps(v,indent=2))
                snap=lambda:page.evaluate("STRATA_S1_QA()")
                def still(n):page.screenshot(path=str(out/f"{name}-{n}.png"))
                def drag(a,b,y=365):
                    page.mouse.move(a,y);page.mouse.down()
                    try:page.mouse.move(b,y,steps=8)
                    finally:page.mouse.up()
                def startup(expected_tiles,expected_lots):
                    page.goto(args.url+"?world=dev-successor&qa=1&approach="+name)
                    page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error').textContent)",timeout=120000)
                    assert snap()["ready"],page.locator("#error").inner_text()
                    assert snap()["feet"] is None and not snap()["playing"]
                    catalog=audit(expected_tiles,expected_lots,"boot")
                    page.locator("[data-tab=settings]").click();page.locator("#dragLook").check()
                    page.locator("#settings-form button[type=submit], #settings-form button:not([type])").last.click()
                    page.locator("#play").click()
                    page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine?.frames>1",timeout=20000)
                    return catalog
                def audit(tiles,lots,label):
                    data=page.evaluate("STRATA_S1_GPU_AUDIT()");save(label+"-readback",data)
                    assert data["domain"]=="DEV-PRISM-ENSEMBLE-v1" and data["backend"]=="WebGL2"
                    assert len([b for b in data["batches"] if b["kind"]==10])==tiles
                    raw=[b for b in data["batches"] if b["kind"]=="successor-exterior"]
                    assert len(raw)==lots==len(data["materialPages"])
                    street=[b for b in data["batches"] if b["kind"]=="road"]
                    street_triangles=153 if tiles==4 else (177 if lots==22 else 133)
                    assert sum(b["count"] for b in street)==3*street_triangles
                    assert data["roadMeshBytes"]==street_triangles*3*28
                    assert all(b["sourceHash"]=="dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c"
                               and b["terrainHash"] in data["sourceCatalog"]["tileHashes"].values()
                               and b["materialPage"]==0 for b in street)
                    assert data["sourceCatalog"]==data["nearSourceCatalog"] and not data["sourceCatalog"]["planHashes"]
                    return {b["parcel"]:b for b in raw}
                def walk_until(predicate,timeout=40000):
                    page.keyboard.down("w")
                    try: page.wait_for_function(predicate,timeout=timeout)
                    finally: page.keyboard.up("w")
                try:
                    if name=="core":
                        west=startup(4,23)
                        assert west[TOWER]["sourceHash"].startswith("2c61c0e0")
                        assert page.evaluate("STRATA_S1_STREAM().source.loads")==23
                        # Facing the hillside, represent the tall/low block from a human eye, not a free camera.
                        drag(420,820)
                        page.wait_for_function("STRATA_S1_QA().engine.yawCd>=6200 && STRATA_S1_QA().engine.yawCd<=6600",timeout=12000)
                        before=snap();still("start-wide")
                        drag(500,748)
                        page.wait_for_function("STRATA_S1_QA().engine.yawCd>=10100 && STRATA_S1_QA().engine.yawCd<=10600",timeout=12000)
                        still("street-spawn")
                        walk_until("""() => {
                            const q=STRATA_S1_QA();
                            return q.playing && q.engine?.windowWest===-10 && q.feet?.[0]>=-98900;
                        }""",60000)
                        after=snap();record=page.evaluate("STRATA_S1_STREAM()");save("window-transfer",record)
                        assert record["windowWest"]==-10 and record["source"]["loads"]==36
                        transfer=record["transfers"][-1]
                        assert transfer["from"]==-11 and transfer["to"]==-10 and transfer["exactPose"]
                        assert transfer["poseBefore"]==transfer["poseAfter"]
                        mid=audit(5,22,"arrived")
                        assert mid[TOWER]["sourceHash"]==west[TOWER]["sourceHash"] and CIVIC in mid
                        drag(802,390)
                        page.wait_for_function("STRATA_S1_QA().engine.yawCd>=3600 && STRATA_S1_QA().engine.yawCd<=3900",timeout=12000)
                        still("arrived-wide")
                        page.mouse.move(636,365);page.mouse.down()
                        try:page.mouse.move(636,300,steps=8)
                        finally:page.mouse.up()
                        page.wait_for_function("STRATA_S1_QA().view?.pitch>=.16",timeout=12000)
                        still("tall-low-slope")
                    else:
                        local=startup(5,22 if name=="tower" else 4)
                        target=TOWER if name=="tower" else CIVIC
                        assert local[target]["sourceHash"].startswith("2c61c0e0" if name=="tower" else "4c419386")
                        page.wait_for_function("(p)=>STRATA_S1_QA().engine.visibleRawParcels.includes(p)",arg=target,timeout=12000)
                        before=snap();still("street-approach")
                        # Pure keyboard movement on the fixed source entrance heading. No pose API.
                        start_y=before["feet"][1]
                        walk_until(f"STRATA_S1_QA().feet?.[1]>={start_y+40} && STRATA_S1_QA().engine.grounded",20000)
                        after=snap();still("ascended")
                        assert after["feet"][1]-start_y>=40
                        trail=page.evaluate("STRATA_S1_TRACE(2000)")["samples"]
                        save("physical-trace",trail)
                        assert len(trail)>2 and all(abs(p["feet"][1]-q["feet"][1])<=22*(q["tick"]-p["tick"]) for p,q in zip(trail,trail[1:]))
                    assert after["tick"]>before["tick"] and after["engine"]["frames"]>before["engine"]["frames"]
                    assert after["engine"]["recoveries"]=="0" and after["engine"]["grounded"]
                    if name!="core":
                        assert math.dist(before["feet"],after["feet"])<700
                        assert target in after["engine"]["visibleRawParcels"]
                        assert after["feet"][2]>before["feet"][2]
                        if name=="civic":assert after["feet"][0]>before["feet"][0]
                    else:
                        page.wait_for_function("STRATA_S1_QA().engine.visibleRawParcels.length>0",timeout=12000)
                    assert len([r for r in requests if r.endswith("/street-rational.json")])==1
                    assert all(r.startswith(origin) or r.startswith("blob:") for r in requests),requests
                    legacy={"/scene.json","/history.json","/city-catalog.json","/release-atlas.json","/strata-score.wav"}
                    assert not any(urlsplit(r).path in legacy or "/city-buildings/" in r or "/successor-input/agc2/" in r for r in requests),requests
                    assert not errors and not bad,(errors,bad)
                    results[name]={"before":before,"after":after,"distanceM":math.dist(before["feet"],after["feet"])/100,
                        "riseCm":after["feet"][1]-before["feet"][1],"passed":True}
                    save("result",results[name])
                except Exception as e:
                    import traceback
                    failed[name]=traceback.format_exc()
                    print(f"FAIL AGC3 real browser {name}: {e}",flush=True)
                finally:
                    save("requests",requests);save("errors",{"pageErrors":errors,"badResponses":bad})
                    if name not in results:
                        still("failed")
                        try:save("failed-state",snap())
                        except Exception:pass
                    context.close()
        finally:
            (out/"run.json").write_text(json.dumps({"browser":args.browser,"approaches":results,"failed":failed},indent=2))
            browser.close()
    assert not failed,repr(failed)
    print("PASS real browser AGC3 paired window crossing and typed civic/tower street ascents",args.browser)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("url");p.add_argument("out",type=Path)
    p.add_argument("--browser",choices=["chromium","firefox"],default="chromium");run(p.parse_args())
