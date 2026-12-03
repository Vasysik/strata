"""Real Pages smoke. Capture precise network failure and fallback, never waive WASM."""
import hashlib,json,sys,time
from pathlib import Path
from playwright.sync_api import sync_playwright
sha,out=sys.argv[1],Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
url="https://vasysik.github.io/strata/"
failed=[]
with sync_playwright() as pw:
 for name in ("chromium","firefox"):
    browser=getattr(pw,name).launch()
    ctx=browser.new_context(viewport={"width":640,"height":360})
    ctx.tracing.start(screenshots=True,snapshots=True,sources=True)
    page=ctx.new_page();errors=[];console=[];requests=[];responses={};objects=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("console",lambda m: console.append({"type":m.type,"text":m.text,"location":m.location}))
    page.on("requestfailed",lambda q: requests.append({"url":q.url,"failure":q.failure}))
    def response(r):
        if r.url.startswith(url):
            responses[r.url]={"status":r.status,"headers":r.headers}
            objects.append(r)
    page.on("response",response)
    result={"url":url,"browser":browser.version,"expected_commit":sha}
    start_time=time.monotonic()
    def state():
        return page.evaluate("""() => ({chunks:window.STRATA?.chunkCount??null,perf:document.querySelector('#perf')?.textContent??null,zone:document.querySelector('#zone')?.textContent??null,readyState:document.readyState,position:window.STRATA?.position??null,resources:performance.getEntriesByType('resource').map(e=>({name:e.name,duration:e.duration,transferSize:e.transferSize,decodedBodySize:e.decodedBodySize}))})""")
    try:
        meta_response=ctx.request.get(url+"build.json",timeout=30000)
        result["build_http"]={"status":meta_response.status,"headers":meta_response.headers}
        assert meta_response.ok,(meta_response.status,meta_response.text()[:300])
        meta=meta_response.json();result["build"]=meta
        (out/(name+"-build.json")).write_text(json.dumps(meta,indent=2))
        assert meta["commit"]==sha and meta["stage"]=="legacy-prototype",meta
        page.goto(url,timeout=60000)
        # Wait for actual WASM request response or failure, separately from HUD.
        deadline=time.monotonic()+30
        wasm_url=url+"core/strata_core.wasm"
        while wasm_url not in responses and not any(q["url"]==wasm_url for q in requests) and time.monotonic()<deadline:
            page.wait_for_timeout(100)
        wasm=responses.get(wasm_url,{})
        result["wasm_http"]=wasm
        # The world can be usable in JS fallback; that is NOT WASM acceptance.
        try:
            page.wait_for_function("() => window.STRATA?.chunkCount >= 25",timeout=30000)
        finally:
            result["startup"]=state()
        assert wasm.get("status")==200, f"WASM HTTP failure: {wasm.get('status')}; {result['startup']}"
        assert "application/wasm" in wasm["headers"].get("content-type",""),wasm
        wr=next(r for r in objects if r.url==wasm_url)
        body=wr.body()
        result["wasm_bytes"]={"length":len(body),"sha256":hashlib.sha256(body).hexdigest(),"magic":body[:4].hex()}
        assert body[:4]==b"\x00asm","WASM body is not a module"
        page.wait_for_function("() => document.querySelector('#perf')?.textContent.includes('RUST/WASM')",timeout=15000)
        page.locator("#start").click()
        page.evaluate("document.exitPointerLock?.()")
        page.wait_for_function("() => !document.pointerLockElement")
        page.keyboard.press("f")
        page.wait_for_function("() => document.querySelector('#zone').textContent.includes('ПОЛЁТ')")
        start=page.evaluate("STRATA.position")
        page.keyboard.down("w")
        try:page.wait_for_function("s=>Math.hypot(STRATA.position.x-s.x,STRATA.position.z-s.z)>5",arg=start,timeout=30000)
        finally:page.keyboard.up("w")
        assert not errors,errors
        result["status"]="pass"
    except Exception as e:
        result.update(status="fail",reason=str(e));failed.append(name)
        print(name,str(e),flush=True)
    finally:
        try:result["final"]=state()
        except Exception as e:result["state_error"]=str(e)
        try:page.screenshot(path=str(out/(name+".png")),timeout=5000)
        except Exception as e:result["screenshot_error"]=str(e)
        result.update(responses=responses,request_failures=requests,console=console,page_errors=errors,elapsed_s=round(time.monotonic()-start_time,3))
        (out/(name+".json")).write_text(json.dumps(result,indent=2))
        ctx.tracing.stop(path=str(out/(name+"-trace.zip")))
        ctx.close();browser.close()
if failed:raise SystemExit("Failed browsers: "+", ".join(failed))
