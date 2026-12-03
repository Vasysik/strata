"""Two actual A10 games, real A07 keyboard input and authenticated C1 pose exchange.
No generated terrain, mock RTC, direct pose writes or E1; private loopback review.
"""
import argparse,json,math,os,pathlib,select,subprocess,threading,time,urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parents[1]
WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
p=argparse.ArgumentParser()
p.add_argument("site",type=pathlib.Path)
p.add_argument("out",type=pathlib.Path)
p.add_argument("--browser",choices=["chromium","firefox"],default="chromium")
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
nodes=[];server=None;pages=[];browsers=[];displays=[];errors=[];requests=[[],[]]
def launch_browser(pw):
    if a.browser=="chromium":return pw.chromium.launch()
    # Real headed Firefox on its own virtual X display. A10/A09 report
    # unavailable WebGL2 in default headless Firefox on the hosted runner.
    # Separate displays preserve real A10 focus/visibility semantics.
    rd,wr=os.pipe()
    try:
        log=(a.out/f"xvfb-{len(displays)}.log").open("w")
        try:proc=subprocess.Popen(["Xvfb","-displayfd",str(wr),"-screen","0","1280x720x24","-nolisten","tcp"],pass_fds=(wr,),stdout=log,stderr=subprocess.STDOUT)
        finally:log.close()
        displays.append(proc)
    finally:os.close(wr)
    try:
        if not select.select([rd],[],[],10)[0]:raise RuntimeError("Xvfb readiness timeout")
        display=os.read(rd,64).decode().strip()
        if not display.isdigit():raise RuntimeError("Xvfb display allocation failed")
    finally:os.close(rd)
    return pw.firefox.launch(headless=False,env=dict(os.environ,DISPLAY=":"+display))
def launch(port):
    env=os.environ.copy()
    for k in ("A08_FEDERATION_PORT","A08_FEDERATION_KEY"):env.pop(k,None)
    log=(a.out/f"node-{port}.log").open("w")
    proc=subprocess.Popen([str(ROOT/"target/debug/strata-a08-spike"),str(port),WORLD],env=env,stdout=log,stderr=subprocess.STDOUT)
    log.close();nodes.append(proc)
    for _ in range(100):
        if proc.poll() is not None:raise RuntimeError("actual Rust node exited")
        try:
            if urllib.request.urlopen(f"http://127.0.0.1:{port}/health",timeout=.2).read()==b"ok":return proc
        except OSError:time.sleep(.1)
    raise RuntimeError("actual node not ready")
def get(page):
    return page.evaluate("""() => JSON.parse(JSON.stringify({
       game:STRATA_S1_QA(),presence:STRATA_A08_QA()
    },(_,v)=>typeof v==='bigint'?v.toString():v))""")
def wait(page,expression,timeout=60000):
    page.wait_for_function(expression,timeout=timeout)
    return get(page)
def shot(page,name):
    page.screenshot(path=str(a.out/(name+".png")))
def check(s):
    assert s["game"]["ready"] and s["game"]["world"]==WORLD,s
    assert s["game"]["replicated"]==0 and s["game"]["engine"]["recoveries"]=="0",s
    assert s["game"]["engine"]["droppedEvents"]=="0",s
def peer_match(receiver,sender):
    recv=get(receiver);remote=recv["presence"]["network"]["peers"][0]["pose"]
    # Real rAF trace records exact tick and global cm from the same A07 controller.
    found=sender.evaluate("""t=>STRATA_S1_TRACE().samples.find(s=>s.tick===Number(t.tick)&&s.feet.every((v,i)=>String(v)===t.feet[i]))??null""",remote)
    assert found,("received pose not in actual sender trace",remote)
    return {"received":remote,"sender":found}
try:
    node_a=launch(8081);node_b=launch(8082)
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(a.site)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as pw:
        try:
            # Separate browser processes so A10 focus/visibility pause is not bypassed.
            for i in range(2):
                browser=launch_browser(pw);browsers.append(browser)
                page=browser.new_context(viewport={"width":960,"height":540}).new_page();pages.append(page)
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("request",lambda req,i=i:requests[i].append(req.url))
                page.goto(base+"?qa=1")
                s=wait(page,"window.STRATA_S1_QA&&STRATA_S1_QA().ready&&window.STRATA_A08_QA&&STRATA_A08_QA()!==null")
                check(s);assert not s["presence"]["active"]
                assert all(x.startswith(base) or x.startswith("blob:") for x in requests[i]),requests[i]
                page.locator('[data-tab="network"]').click()
                page.locator("#a08-join").click()
                wait(page,"STRATA_A08_QA().active")
                assert not any(x.startswith("http://127.0.0.1:808") for x in requests[i]),"synthetic discovery before real pose"
                shot(page,f"{i}-connected-menu")
                page.locator("#play").click()
                wait(page,"STRATA_S1_QA().playing&&STRATA_S1_QA().phase>=1&&STRATA_A08_QA().local!==null")
            start=[wait(page,"STRATA_S1_QA().playing&&STRATA_A08_QA().network?.authenticated===1&&STRATA_A08_QA().network.peers.length===1") for page in pages]
            for s in start:check(s);assert s["presence"]["network"]["e1Peers"]==0
            initial_matches=[peer_match(pages[0],pages[1]),peer_match(pages[1],pages[0])]
            # Walk on actual existing road toward +X; steering derived from the observed view.
            directions=[("w",0),("w+d",math.pi/4),("d",math.pi/2),("s+d",3*math.pi/4),("s",math.pi),("s+a",-3*math.pi/4),("a",-math.pi/2),("w+a",-math.pi/4)]
            for i,page in enumerate(pages):
                s=get(page);assert s["game"]["playing"],s
                before=s["game"]["feet"];angle=math.pi/2-s["game"]["view"]["yaw"]
                keys=min(directions,key=lambda d:abs(math.atan2(math.sin(angle-d[1]),math.cos(angle-d[1]))))[0].split("+")
                for k in keys:page.keyboard.down(k)
                try:
                    page.wait_for_function("q=>STRATA_S1_QA().playing&&STRATA_S1_QA().feet[0]>q+50",arg=before[0],timeout=15000)
                finally:
                    for k in reversed(keys):page.keyboard.up(k)
                shot(page,f"{i}-actual-walk")
            moved=[wait(page,"STRATA_A08_QA().network.peers.length===1") for page in pages]
            for i,s in enumerate(moved):
                check(s);assert s["game"]["feet"][0]>start[i]["game"]["feet"][0]+50
            # Peer observation must include movement (not merely periodic static samples).
            for i,page in enumerate(pages):
                x=start[1-i]["game"]["feet"][0]
                page.wait_for_function("x=>STRATA_A08_QA().network.peers.some(p=>Number(p.pose.feet[0])>x+50)",arg=x,timeout=15000)
            moving_matches=[peer_match(pages[0],pages[1]),peer_match(pages[1],pages[0])]
            node_a.terminate();node_a.wait(timeout=10)
            after=[wait(page,"STRATA_A08_QA().network.bootstrap['http://127.0.0.1:8081']===false&&STRATA_A08_QA().network.bootstrap['http://127.0.0.1:8082']===true&&STRATA_A08_QA().network.peers.length===1") for page in pages]
            for i,page in enumerate(pages):
                count=after[i]["presence"]["network"]["metrics"]["poses"]
                page.wait_for_function("n=>STRATA_A08_QA().network.metrics.poses>n",arg=count,timeout=15000)
                check(get(page));shot(page,f"{i}-bootstrap-loss")
            # getStats sampling is asynchronous. Require an actual selected pair
            # with traffic on BOTH clients, not a nomination/bytes heuristic.
            final=[wait(page,"STRATA_A08_QA().network.metrics.rtc.length===1&&STRATA_A08_QA().network.metrics.rtc.every(r=>r.bytesSent>0&&r.bytesReceived>0)",timeout=15000) for page in pages]
            for s in final:
                assert s["presence"]["network"]["e1Peers"]==0
                assert s["presence"]["network"]["metrics"]["poses"]>0
                assert s["presence"]["network"]["metrics"]["rtc"]
                assert all(r["bytesSent"]>0 and r["bytesReceived"]>0 for r in s["presence"]["network"]["metrics"]["rtc"])
            (a.out/"actual-presence-progress.json").write_text(json.dumps({"world":WORLD,"browser":a.browser,"start":start,"moving":moving_matches,"initial":initial_matches,"after":final,"stage":"verified pose exchange and bootstrap loss; disconnect not yet tested","E1":False,"replicated":0},indent=2))
            # Real Escape is the supported gameplay menu action during pointer lock.
            # Do not force-click, dispatch DOM events or manipulate the controller.
            page=pages[0];page.keyboard.press("Escape")
            wait(page,"!STRATA_S1_QA().playing&&document.querySelector('#menu').open",timeout=10000)
            page.locator('[data-tab="network"]').click();page.locator("#a08-leave").click()
            wait(page,"!STRATA_A08_QA().active");shot(page,"disconnect-menu")
            page.locator("#play").click();wait(page,"STRATA_S1_QA().playing")
            page.wait_for_function("t=>STRATA_S1_QA().tick>t",arg=final[0]["game"]["tick"],timeout=15000)
            check(get(page));assert not get(page)["presence"]["active"]
            assert not errors,errors
            allowed=(base,"http://127.0.0.1:8081/","http://127.0.0.1:8082/","blob:")
            assert all(x.startswith(allowed) for req in requests for x in req),requests
            (a.out/"actual-presence.json").write_text(json.dumps({"world":WORLD,"browser":a.browser,"start":start,"moving":moving_matches,"initial":initial_matches,"after":final,"E1":False,"replicated":0,"public":False},indent=2))
            print("Actual A10 keyboard locomotion and authenticated peer pose parity; bootstrap loss and offline continuation PASS",flush=True)
        finally:
            for i,page in enumerate(pages):
                try:
                    (a.out/f"last-{i}.json").write_text(json.dumps(get(page),indent=2))
                    shot(page,f"last-{i}")
                except Exception as e:print("capture",e)
            (a.out/"page-errors.json").write_text(json.dumps(errors))
            for browser in browsers:browser.close()
finally:
    if server:server.shutdown();server.server_close()
    for proc in nodes+displays:
        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
