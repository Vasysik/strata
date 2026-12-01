"""Verify the live deployed catalog against the accepted #30 package and exact main SHA.

The approved PR package is a byte reference, not a claim that the live deploy
has that PR merge SHA. Only the two deployment metadata files may differ.
No HTTP interception, response replacement, retries or fallback on CDN errors.
"""
import hashlib
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from diagnostic_pages_build import verify,PINS
from diagnostic_pages_smoke import run_case

site=Path(sys.argv[1]).resolve()
sha=sys.argv[2]
out=Path(sys.argv[3]).resolve()
out.mkdir(parents=True,exist_ok=True)
verify(site)
origin="https://vasysik.github.io"
root=origin+"/strata/"
catalog_url=root+"experiments/"
failed=[]
def digest(data):
    return hashlib.sha256(data).hexdigest()
def need(ok, reason):
    if not ok: raise ValueError(reason)

with sync_playwright() as pw:
    for name in ("chromium","firefox"):
        kwargs={"args":["--enable-unsafe-swiftshader"]} if name=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True,"webgl.disabled":False,"gfx.webrender.software":True}}
        browser=getattr(pw,name).launch(**kwargs)
        try:
            ctx=browser.new_context()
            report={"browser":browser.version,"expected_commit":sha,"files":{},"status":"pass"}
            try:
                # The reference package contains the reviewed PR build metadata.
                # Live main metadata must identify the exact owner-merged commit.
                live_root={}
                expected_files=sorted(p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file() and p.name!=".nojekyll")
                for path in expected_files:
                    url=root+path
                    entry={"url":url}
                    report["files"][path]=entry
                    try:
                        response=ctx.request.get(url,timeout=30000,max_redirects=0)
                        entry.update(status=response.status,headers=response.headers)
                        need(response.status==200,"HTTP "+str(response.status)+" "+url)
                        body=response.body(); entry["sha256"]=digest(body);entry["length"]=len(body)
                        # Record actual root bytes even if identity validation fails.
                        if not path.startswith("experiments/"):
                            live_root[path]=entry["sha256"]
                        if path.endswith(".wasm"):
                            need("application/wasm" in response.headers.get("content-type","") and body[:4]==b"\x00asm","invalid WASM "+url)
                        if path=="build.json":
                            meta=json.loads(body);report["build"]=meta
                            need(meta=={"commit":sha,"ref":"refs/heads/main","stage":"legacy-prototype","network":"experimental"},"live build mismatch "+str(meta))
                        elif path=="experiments/catalog.json":
                            catalog=json.loads(body)
                            need(catalog["pins"]==PINS,"live catalog pins differ")
                            report["catalog_root_sha256"]=catalog["legacy_root_sha256"]
                        else:
                            need(body==(site/path).read_bytes(),"byte mismatch "+url)
                    except Exception as e:
                        entry["error"]=str(e);failed.append(name+"/"+path);report["status"]="fail"
                # .nojekyll is intentionally hidden on some hosts; verify its
                # committed empty bytes via the accepted package, not HTTP routing.
                live_root[".nojekyll"]=digest((site/".nojekyll").read_bytes())
                try:
                    need(report.get("catalog_root_sha256")==live_root,"catalog legacy-root digest mismatch")
                except Exception as e:
                    report["error"]=str(e);failed.append(name+"/catalog-root");report["status"]="fail"
            finally:
                (out/(name+"-http-integrity.json")).write_text(json.dumps(report,indent=2))
                ctx.close()
            for agent in PINS["agents"]:
                dest=out/(name+"-"+agent);dest.mkdir(exist_ok=True)
                ctx=browser.new_context(viewport={"width":1312,"height":900},accept_downloads=True)
                ctx.tracing.start(screenshots=True,snapshots=True,sources=True)
                page=ctx.new_page();errors=[];responses={};requests=[];console=[];external=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("console",lambda m:console.append({"type":m.type,"text":m.text}))
                page.on("requestfailed",lambda q:requests.append({"url":q.url,"failure":q.failure}))
                page.on("request",lambda q:external.append(q.url) if not q.url.startswith(root) else None)
                page.on("response",lambda r:responses.update({r.url:{"status":r.status,"mime":r.headers.get("content-type","")}}))
                result={"status":"pass","browser":browser.version,"source":PINS["agents"][agent]["sha"],"expected_commit":sha}
                try:
                    response=page.goto(catalog_url,timeout=60000)
                    need(response.status==200,"catalog HTTP failure")
                    need(page.locator("a[href='"+agent+"/']").count()==1,"catalog link missing")
                    run_case(page,agent,catalog_url+agent+"/",dest,site,responses)
                    need(not errors and not external and not requests,(errors,external,requests))
                    need(all(v["status"]<400 for v in responses.values()),responses)
                except Exception as e:
                    result.update(status="fail",reason=str(e));failed.append(name+"/"+agent)
                    try:page.screenshot(path=str(dest/"failure.png"),timeout=5000)
                    except Exception:pass
                finally:
                    result.update(errors=errors,responses=responses,request_failures=requests,external=external,console=console)
                    (dest/"result.json").write_text(json.dumps(result,indent=2))
                    ctx.tracing.stop(path=str(dest/"trace.zip"));ctx.close()
        finally:browser.close()
print("live failures:",failed,flush=True)
if failed:raise SystemExit(1)
