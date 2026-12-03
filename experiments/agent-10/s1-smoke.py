"""Run the actual S1 browser route; producer/A11 supplies physical input sequence.
No fake runtime, pose setters or synthetic portal events. Requires reviewed staged bundle."""
import argparse
import json
import math
import time
import csv
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

def drive_route(page, checkpoints, snapshot, capture, evidence, out, on_checkpoint=None):
    """Feedback only from read-only observations, motion only through real keyboard events."""
    directions=[("w",0),("w+d",math.pi/4),("d",math.pi/2),("s+d",3*math.pi/4),
                ("s",math.pi),("s+a",-3*math.pi/4),("a",-math.pi/2),("w+a",-math.pi/4)]
    reached_tick=-1
    def steer(target, strict):
        nonlocal reached_tick
        deadline=time.monotonic()+45
        best=float("inf")
        improved=time.monotonic()
        pulse_index=0
        tolerance=6 if strict else 12
        vertical=8 if strict else 34
        while time.monotonic()<deadline:
            s=snapshot()
            assert s["ready"] and s["playing"], ("controller stopped",s)
            assert s["engine"]["recoveries"]=="0" and s["engine"]["droppedEvents"]=="0"
            # Inspect real rAF-observed positions, not just the slower Playwright
            # polling instant. An input may cross a waypoint then coast past it.
            hit=page.evaluate("""q=>{
              const t=STRATA_S1_TRACE(512);
              if(t.overflow)throw Error('physical trace overflow');
              return t.samples.find(s=>s.tick>=q.after && s.grounded &&
                Math.hypot(s.feet[0]-q.target[0],s.feet[2]-q.target[2])<=q.tolerance &&
                Math.abs(s.feet[1]-q.target[1])<=q.vertical)??null;
            }""",arg={"after":reached_tick,"target":target,"tolerance":tolerance,"vertical":vertical})
            if hit is not None:
                reached_tick=hit["tick"]
                return s,hit
            dx,dy,dz=[v-p for v,p in zip(target,s["feet"])]
            dist=math.hypot(dx,dz)
            metric=dist+abs(dy)
            if metric<best-3:
                best=metric;improved=time.monotonic()
            if time.monotonic()-improved>12:
                raise AssertionError(("stalled on actual waypoint",target,s))
            if dist<3:
                page.wait_for_timeout(34)
                continue
            yaw=s["view"]["yaw"]
            angle=math.atan2(dx,-dz)-yaw
            keys=min(directions,key=lambda d:abs(math.atan2(math.sin(angle-d[1]),math.cos(angle-d[1]))))[0].split("+")
            # Real user crouch key for close precision; no physics setting or
            # threshold change. Observe fixed tick progress instead of holding
            # a key for a wall-clock pulse on a slow software GPU.
            forward=dx*math.sin(yaw)-dz*math.cos(yaw)
            right=dx*math.cos(yaw)+dz*math.sin(yaw)
            minor,major=min(abs(forward),abs(right)),max(abs(forward),abs(right))
            pulse=dist
            pulse_index+=1
            if minor>15 and major>1.5*minor and pulse_index%3==1:
                # Correct cross-track error along the real smaller local axis
                # before pressing into the obstacle on the dominant axis.
                keys=[("w" if forward>0 else "s") if abs(forward)<abs(right) else ("d" if right>0 else "a")]
                pulse=minor
            if pulse<=35: keys=["c",*keys]
            until=s["tick"]+max(1,min(8 if pulse!=dist else 12,int(pulse/6)))
            heartbeat=page.evaluate('STRATA_S1_HEARTBEAT()')
            for key in keys:page.keyboard.down(key)
            try:
                page.wait_for_function("""q=>{
                  const s=STRATA_S1_QA();
                  if(!s.ready||!s.playing)return true;
                  return s.tick>=q.until || Math.hypot(s.feet[0]-q.target[0],s.feet[2]-q.target[2])<=q.tolerance;
                }""",arg={"until":until,"target":target,"tolerance":tolerance},timeout=1500)
            except PlaywrightTimeout:
                # A short input pulse may be interrupted by a verified GPU
                # transaction or a slow software-rendered frame. Always release
                # keys; retry only while the same 45s waypoint/12s progress
                # budgets still hold. A dead controller cannot pass.
                after=snapshot()
                observed=page.evaluate('STRATA_S1_HEARTBEAT()')
                with (out/"slow-pulses.jsonl").open("a") as log:
                    log.write(json.dumps({"target":target,"until":until,"before":s,"after":after,"heartbeatBefore":heartbeat,"heartbeatAfter":observed})+"\n")
                assert after["ready"] and after["playing"], ("controller stopped",after)
                assert after["engine"]["recoveries"]==after["engine"]["droppedEvents"]=="0"
                if observed["stream"] and observed["stream"]["error"]:
                    raise AssertionError(("stream failure",observed))
            finally:
                for key in reversed(keys):page.keyboard.up(key)
        raise AssertionError(("waypoint timeout",target,snapshot()))
    discovered=False
    for i,cp in enumerate(checkpoints):
        s,hit=steer(cp["feet"],cp["strict"])
        evidence.append({"waypoint":i,"target":cp,"observed":hit,**s})
        if cp["strict"]:
            capture(cp["phase"])
        if on_checkpoint is not None:
            on_checkpoint(cp,s,hit)
            continue
        if cp["phase"]=="apartment" and cp["strict"]:
            assert not discovered and s["phase"]==4 and hit["phase"]==4,("room discovery gate",s,hit)
            page.keyboard.press("f")
            assert snapshot()["phase"]==5
            assert page.locator("#history li").count()>0
            capture("history")
            page.locator("#play").click()
            page.keyboard.press("n")
            text="S1 historical field note <img src=x onerror=alert(1)>"
            page.locator("#note").fill(text)
            page.locator("#save-note").click()
            page.wait_for_function("STRATA_S1_QA().phase===6 && STRATA_S1_QA().notes===1")
            assert snapshot()["signed"][0]["replicated"]==0
            assert text in page.locator("#notes").inner_text() and page.locator("#notes img").count()==0
            capture("notebook")
            page.locator("#play").click()
            discovered=True
    if on_checkpoint is None:assert discovered

def run(root, actions_path, out, engine):
    build = json.loads((root / "build.json").read_text())
    assert build["stage"] == "s1-offline-candidate" and build["network"] == "offline"
    actions = json.loads(actions_path.read_text()) if actions_path else None
    if actions is not None:
        assert isinstance(actions, list) and 1 <= len(actions) <= 500
    checkpoints=json.loads((root/"scene.json").read_text())["route"]["checkpoints"] if actions is None else None
    if checkpoints is not None:
        assert 1<=len(checkpoints)<=4096
    out.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    errors, external, evidence = [], [], []
    try:
        with sync_playwright() as pw:
            kwargs={"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]} if engine=="chromium" else ({"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}} if engine=="firefox" else {})
            browser = getattr(pw, engine).launch(**kwargs)
            ctx = browser.new_context(viewport={"width": 1280, "height": 720}, accept_downloads=True, record_video_dir=str(out / "video"), record_video_size={"width":1280,"height":720})
            ctx.tracing.start(screenshots=True, snapshots=True, sources=True)
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: external.append(r.url) if not r.url.startswith(base) and not r.url.startswith("blob:") else None)
            def snapshot():
                return page.evaluate("STRATA_S1_QA()")
            try:
                page.goto(base + "?qa=1")
                page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error')?.textContent)", timeout=30000)
                assert snapshot()["ready"], page.locator("#menu").inner_text()
                gpu_start=page.evaluate("STRATA_S1_GPU_AUDIT()")
                (out/"gpu-audit-start.json").write_text(json.dumps(gpu_start,indent=2))
                assert gpu_start["backend"]=="WebGL2"
                page.screenshot(path=str(out / "menu.png"))
                page.locator("#play").click()
                page.wait_for_function("STRATA_S1_QA().phase===1")
                start = snapshot()
                assert start["world"] == build["world_id"] and start["planHash"] == build["plan_hash"]
                page.wait_for_function("STRATA_S1_QA().engine.frames>0 && STRATA_S1_QA().engine.triangles>0")
                page.screenshot(path=str(out / "street.png"))
                # Browser automation may not provide relative mouse events while
                # native pointer lock is active. The real drag fallback is also
                # a supported user path. Test it in a separate context below;
                # the route itself remains physical keyboard-only.
                if checkpoints is not None:
                    drive_route(page,checkpoints,snapshot,lambda name:page.screenshot(path=str(out/f"{name}.png")),evidence,out)
                for a in actions or []:
                    kind = a["action"]
                    if kind == "walk":
                        keys = a["keys"]
                        assert 1 <= len(keys) <= 4 and len(set(keys)) == len(keys)
                        assert all(k in ("w","a","s","d","Shift","c","e","q","Space") for k in keys)
                        ms = a["ms"]
                        assert type(ms) is int and 1 <= ms <= 5000
                        for k in keys:
                            page.keyboard.down(k)
                        try:
                            page.wait_for_timeout(ms)
                        finally:
                            for k in reversed(keys):
                                page.keyboard.up(k)
                    elif kind == "look":
                        dx, dy = a["dx"], a["dy"]
                        assert type(dx) is int and type(dy) is int and abs(dx) <= 400 and abs(dy) <= 300
                        page.mouse.move(640, 360)
                        if page.evaluate("document.pointerLockElement !== document.querySelector('#view')"):
                            page.mouse.down()
                            try:
                                page.mouse.move(640+dx, 360+dy, steps=4)
                            finally:
                                page.mouse.up()
                        else:
                            page.mouse.move(640+dx, 360+dy, steps=4)
                    elif kind == "checkpoint":
                        phase = a["phase"]
                        assert type(phase) is int and 1 <= phase <= 10
                        page.wait_for_function("(p)=>STRATA_S1_QA().phase===p", arg=phase, timeout=5000)
                        page.screenshot(path=str(out / f"phase-{phase}.png"))
                    elif kind == "discover":
                        assert snapshot()["phase"] == 4
                        page.keyboard.press("f")
                        assert snapshot()["phase"] == 5
                        assert page.locator("#history li").count() > 0
                        page.screenshot(path=str(out / "history.png"))
                        page.locator("#play").click()
                    elif kind == "note":
                        assert snapshot()["phase"] == 5
                        page.keyboard.press("n")
                        text = "S1 historical field note <img src=x onerror=alert(1)>"
                        page.locator("#note").fill(text)
                        page.locator("#save-note").click()
                        page.wait_for_function("STRATA_S1_QA().phase===6 && STRATA_S1_QA().notes===1")
                        assert snapshot()["signed"][0]["replicated"]==0
                        assert text in page.locator("#notes").inner_text() and page.locator("#notes img").count() == 0
                        page.screenshot(path=str(out / "notebook.png"))
                        page.locator("#play").click()
                    else:
                        raise AssertionError(f"Unknown action: {kind}")
                    s = snapshot()
                    assert s["ready"] and s["world"] == start["world"] and s["planHash"] == start["planHash"]
                    evidence.append({k: s[k] for k in ("phase","feet","tick","view","notes")})
                page.wait_for_function("STRATA_S1_QA().phase===10", timeout=5000)
                final = snapshot()
                assert final["tick"] > start["tick"] and final["notes"] == 1
                assert final["engine"]["recoveries"]=="0" and final["engine"]["droppedEvents"]=="0"
                if checkpoints is not None:
                    # Street spawn is elevated by the real terrain. Compare the
                    # actual entry floor to the real stair landing, not street Y.
                    entry=next(s for s in evidence if s["target"]["phase"]=="entry" and s["target"]["strict"])
                    stair=next(s for s in evidence if s["target"]["phase"]=="stairs" and s["target"]["strict"])
                    required=stair["target"]["feet"][1]-entry["target"]["feet"][1]
                    assert required>100
                    assert stair["observed"]["feet"][1]-entry["observed"]["feet"][1]>=required-16
                else:
                    assert max(s["feet"][1] for s in evidence if s["feet"])-min(s["feet"][1] for s in evidence if s["feet"])>100
                page.screenshot(path=str(out / "returned.png"))
                trace=page.evaluate("STRATA_S1_TRACE()")
                assert not trace["overflow"] and len(trace["samples"])>1
                assert all(a["tick"]<b["tick"] for a,b in zip(trace["samples"],trace["samples"][1:]))
                (out/"route-trace.json").write_text(json.dumps(trace,indent=2))
                with (out/"route-trace.csv").open("w") as f:
                    writer=csv.writer(f);writer.writerow(["tick","x_cm","y_cm","z_cm","phase","grounded","room"])
                    writer.writerows([s["tick"],*s["feet"],s["phase"],s["grounded"],s["room"]] for s in trace["samples"])
                gpu_end=page.evaluate("STRATA_S1_GPU_AUDIT()")
                assert {k:v for k,v in gpu_end.items() if k!='revision'}=={k:v for k,v in gpu_start.items() if k!='revision'}
                stream=page.evaluate('STRATA_S1_STREAM()')
                if build.get('streaming'):
                    assert stream and stream['commits']>=2 and not stream['error'] and len(stream['proofs'])==stream['commits']
                    (out/'stream-evidence.json').write_text(json.dumps(stream,indent=2))
                (out/"gpu-audit-end.json").write_text(json.dumps(gpu_end,indent=2))
                (out/"renderer-sources.json").write_text(json.dumps(gpu_end["sourceCatalog"],indent=2))
                assert final["signed"] and final["replicated"]==0
                assert final["signed"][0]["counter"]=="1" and final["engine"]["frames"]>0 and final["engine"]["triangles"]>0
                page.keyboard.press("n")
                with page.expect_download() as dl:
                    page.locator("#export").click()
                dl.value.save_as(str(out / "signed-notebook.json"))
                exported=json.loads((out/"signed-notebook.json").read_text())
                assert exported["world"]==start["world"] and exported["replicated"]==0
                assert exported["notes"][0]["frameHex"]==final["signed"][0]["frameHex"]
                page.reload()
                page.wait_for_function("STRATA_S1_QA().ready")
                page.locator('[data-tab="notebook"]').click()
                assert "S1 historical field note" in page.locator("#notes").inner_text()
                assert snapshot()["notes"] == 1 and snapshot()["signed"]==final["signed"] and snapshot()["replicated"]==0
                reloaded_gpu=page.evaluate("STRATA_S1_GPU_AUDIT()")
                assert {k:v for k,v in reloaded_gpu.items() if k!="revision"}=={k:v for k,v in gpu_start.items() if k!="revision"}
                page.screenshot(path=str(out/"notebook-reloaded.png"))
                assert not errors, errors
                assert not external, external
                # Test actual desktop drag on the existing foreground page.
                # No second unfocused Firefox window, no injected mouse events.
                page.bring_to_front()
                page.locator('[data-tab="settings"]').click()
                page.locator("#dragLook").check()
                page.locator("#settings-form button",has_text="Применить").click()
                page.locator("#play").click()
                page.wait_for_function("STRATA_S1_QA().phase===1 && STRATA_S1_QA().playing")
                assert page.evaluate("document.pointerLockElement===null")
                before=page.evaluate("STRATA_S1_QA().view.yaw")
                box=page.locator("#view").bounding_box()
                x,y=box["x"]+box["width"]*.5,box["y"]+box["height"]*.5
                assert page.evaluate("([x,y])=>document.elementFromPoint(x,y).id==='view'",[x,y])
                page.mouse.move(x,y)
                page.mouse.down()
                try:
                    page.mouse.move(x+100,y,steps=8)
                    page.wait_for_function("(v)=>Math.abs(STRATA_S1_QA().view.yaw-v)>0.01",arg=before,timeout=5000)
                finally: page.mouse.up()
                after=page.evaluate("STRATA_S1_QA()")
                assert after["playing"] and abs(after["view"]["yaw"]-before)>.01
                assert abs(after["engine"]["yawCd"]-round(after["view"]["yaw"]*18000/math.pi))<=1
                (out/"mouse-drag.json").write_text(json.dumps({"before":before,"after":after["view"]["yaw"],"physicalYawCd":after["engine"]["yawCd"],"input":"foreground Playwright mouse drag using player setting"}))
                page.screenshot(path=str(out/"mouse-drag.png"))
                (out / "result.json").write_text(json.dumps({"build":build,"browser":engine,"start":start,"end":final,"actions":evidence,"errors":errors,"external":external}, indent=2))
            finally:
                if not page.is_closed():
                    try:
                        (out/"last-state.json").write_text(json.dumps(snapshot(),indent=2))
                        page.screenshot(path=str(out/"last-state.png"))
                        (out/"partial-trace.json").write_text(json.dumps(page.evaluate("STRATA_S1_TRACE()")))
                        (out/"heartbeat.json").write_text(json.dumps(page.evaluate("STRATA_S1_HEARTBEAT()"),indent=2))
                        (out/"last-stream.json").write_text(json.dumps(page.evaluate("STRATA_S1_STREAM()"),indent=2))
                        (out/"waypoints.json").write_text(json.dumps(evidence))
                    except Exception:
                        pass
                try: (out/"ui-status.txt").write_text(page.locator("#menu").inner_text())
                except Exception: pass
                ctx.tracing.stop(path=str(out / "trace.zip"))
                (out / "errors.json").write_text(json.dumps(errors))
                ctx.close()
                browser.close()
    finally:
        server.shutdown()
        server.server_close()

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("route_inputs", help="use auto for actual packaged A05 checkpoints, or a JSON action script")
    p.add_argument("out", type=Path)
    p.add_argument("--browser", choices=["chromium","firefox","webkit"], default="chromium")
    a = p.parse_args()
    run(a.root.resolve(), None if a.route_inputs=="auto" else Path(a.route_inputs).resolve(), a.out.resolve(), a.browser)
