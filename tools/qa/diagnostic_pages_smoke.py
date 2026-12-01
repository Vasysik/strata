"""Same downloaded Pages artifact, all six runtime diagnostics under /strata/."""
import hashlib
import json
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
from diagnostic_pages_build import verify,PINS

def a10(page, url, out):
    page.goto(url)
    page.locator("#enter").click()
    for _ in range(10): page.keyboard.press("d")
    for _ in range(6): page.locator('[data-dir="2"]').click()
    assert page.locator("#history li").count() == 3
    note = '<img src=x onerror=alert(1)>'
    page.locator("#note").fill(note)
    page.locator("#share").check()
    page.locator("#save-note").click()
    assert note in page.locator("#notes").inner_text()
    assert page.locator("#notes img").count() == 0
    assert "pending: 1" in page.locator("#status").inner_text()
    page.locator("#pause").click()
    page.locator("#contrast").check()
    page.locator("#resume").click()
    assert page.locator("body.high").count() == 1
    page.reload()
    page.locator("#enter").click()
    assert note in page.locator("#notes").inner_text()
    assert "replicated: 0" in page.locator("#status").inner_text()
    with page.expect_download() as dl:
        page.locator("#export").click()
    dl.value.save_as(str(out/"export.json"))
    assert json.loads((out/"export.json").read_text())["notes"]
    page.screenshot(path=str(out/"exploration.png"),full_page=True)
    page.evaluate("localStorage.setItem('strata:a10:fixture:v1','broken')")
    page.reload()
    assert "повреждено" in page.locator("#notice").inner_text()
    page.locator("#enter").click()
    assert page.evaluate("localStorage.getItem('strata:a10:fixture:v1')") == "broken"


def run_case(page,agent,url,out,site,responses):
    if agent=="a10":
        a10(page,url,out)
        return
    page.goto(url+("?packaged=1&backend=webgl" if agent=="a02" else ""))
    if agent=="a01":
        page.locator('#status[data-result="pass"]').wait_for(timeout=30000)
        assert page.locator("#vectors").inner_text().strip()==(site/"experiments/a01/vectors.txt").read_text().strip()
    elif agent=="a02":
        cap=page.evaluate("""()=>{const c=document.createElement("canvas"),gl=c.getContext("webgl2");if(!gl)return {webgl2:false};const ext=gl.getExtension("WEBGL_debug_renderer_info");return {webgl2:true,version:gl.getParameter(gl.VERSION),renderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER)}}""")
        (out/"gpu-capability.json").write_text(json.dumps(cap,indent=2))
        assert cap["webgl2"],"actual WebGL2 context unavailable"
        page.wait_for_function("window.STRATA_A02?.ready && STRATA_A02.frames >= 3",timeout=30000)
        state=page.evaluate("STRATA_A02")
        assert state["backend"]=="WebGL2" and state["depthTest"]["passed"] and state["triangles"]>1000 and state["culledChunks"]>0,state
        page.select_option("#resolution","640")
        page.wait_for_function("document.querySelector('canvas').width===640")
        assert page.locator("canvas").evaluate("c=>c.height")==360
        (out/"renderer.json").write_text(json.dumps(state,indent=2))
    elif agent=="a04":
        assert page.locator("h2").count()>=6 and page.locator("pre").count()>=6
        graph=page.evaluate("async()=>await (await fetch('./graph.json')).json()")
        assert graph and "Settlement" in page.locator("h2").all_text_contents()
        (out/"graph-sha256.txt").write_text(hashlib.sha256((site/"experiments/a04/graph.json").read_bytes()).hexdigest())
    elif agent=="a06":
        page.wait_for_function("document.documentElement.dataset.ready==='true'")
        pixels=page.evaluate("""async()=>{const c=document.querySelector('#atlas'),b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
            const digest=async x=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',x)),v=>v.toString(16).padStart(2,'0')).join('');
            const r=document.querySelector('#rough'),rgba=r.getContext('2d').getImageData(0,0,r.width,r.height).data,rough=new Uint8Array(r.width*r.height);
            for(let i=0;i<rough.length;i++)rough[i]=rgba[4*i];
            return {size:[c.width,c.height],rgba:await digest(b),rough:await digest(rough),panels:document.querySelectorAll('figure canvas').length}}""")
        assert pixels["size"]==[408,204] and pixels["panels"]==3,pixels
        assert pixels["rgba"]==PINS["agents"][agent]["files"]["albedo.rgba"]
        assert pixels["rough"]==PINS["agents"][agent]["files"]["roughness.r8"]
        (out/"pixels.json").write_text(json.dumps(pixels))
    elif agent=="a07":
        page.wait_for_function("document.querySelector('#status').textContent.includes('Rust/WASM active')")
        page.bring_to_front();page.click("h1")
        page.wait_for_function("JSON.parse(document.querySelector('#pose').textContent).tick>0")
        before=json.loads(page.locator("#pose").inner_text())
        page.keyboard.down("KeyW")
        try:page.wait_for_function("x=>JSON.parse(document.querySelector('#pose').textContent).feet[0]>x+0.3",arg=before["feet"][0],timeout=15000)
        finally:page.keyboard.up("KeyW")
        after=json.loads(page.locator("#pose").inner_text())
        assert after["tick"]>before["tick"]
        (out/"pose.json").write_text(json.dumps({"before":before,"after":after}))
    wasm={"a01":"strata_web.wasm","a02":"strata_a02.wasm","a07":"strata_a07_controller.wasm"}.get(agent)
    if wasm:
        response=responses[url+wasm]
        assert response["status"]==200 and "application/wasm" in response["mime"]
    page.screenshot(path=str(out/"screen.png"),full_page=True)

def main(root,out):
    site=root/"strata";verify(site)
    out.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin=f"http://127.0.0.1:{server.server_port}"
    url=origin+"/strata/experiments/"
    failures=[]
    try:
        with sync_playwright() as pw:
            for name in ("chromium","firefox"):
                kwargs={"args":["--enable-unsafe-swiftshader"]} if name=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True,"webgl.disabled":False,"gfx.webrender.software":True}}
                browser=getattr(pw,name).launch(**kwargs)
                try:
                    for agent in PINS["agents"]:
                        dest=out/(name+"-"+agent);dest.mkdir()
                        ctx=browser.new_context(viewport={"width":1312,"height":900},accept_downloads=True)
                        ctx.tracing.start(screenshots=True,snapshots=True,sources=True)
                        page=ctx.new_page();errors=[];responses={};external=[];console=[]
                        page.on("console",lambda m:console.append({"type":m.type,"text":m.text}))
                        page.on("pageerror",lambda e:errors.append(str(e)))
                        page.on("response",lambda r:responses.update({r.url:{"status":r.status,"mime":r.headers.get("content-type","")}}))
                        def route(r):
                            if not r.request.url.startswith(origin+"/"):
                                external.append(r.request.url);r.abort()
                            else:r.continue_()
                        page.route("**/*",route)
                        result={"status":"pass","browser":browser.version,"source":PINS["agents"][agent]["sha"]}
                        try:
                            page.goto(url)
                            assert page.locator("a[href='"+agent+"/']").count()==1
                            run_case(page,agent,url+agent+"/",dest,site,responses)
                            assert not errors and not external,(errors,external)
                            assert all(v["status"]<400 for v in responses.values()),responses
                        except Exception as e:
                            result.update(status="fail",reason=str(e));failures.append(name+"/"+agent)
                            try:result["page_status"]=page.locator("#status").inner_text(timeout=1000)
                            except Exception:pass
                            try:page.screenshot(path=str(dest/"failure.png"),timeout=5000)
                            except Exception:pass
                        finally:
                            result.update(errors=errors,responses=responses,external=external,console=console)
                            (dest/"result.json").write_text(json.dumps(result,indent=2))
                            ctx.tracing.stop(path=str(dest/"trace.zip"));ctx.close()
                finally:browser.close()
    finally:server.shutdown();server.server_close()
    verify(site)
    print("diagnostic failures:",failures,flush=True)
    if failures:raise SystemExit(1)

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
