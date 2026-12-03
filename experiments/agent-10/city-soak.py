"""30+ wall-clock minutes of real keyboard locomotion over actual city streets.
No accelerated clock, idle waiting to fill duration, pose injection, or fixture.
"""
import argparse,importlib.util,json,hashlib,math,statistics,threading,time
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
spec=importlib.util.spec_from_file_location("route_driver",Path(__file__).with_name("s1-smoke.py"))
driver=importlib.util.module_from_spec(spec);spec.loader.exec_module(driver)
class DurationReached(Exception):pass
def main():
 p=argparse.ArgumentParser();p.add_argument("site",type=Path);p.add_argument("out",type=Path);p.add_argument("--browser",choices=["chromium","firefox"],required=True);p.add_argument("--full-tour",action="store_true",help="Require physical coverage of every occupied and attachment chunk in addition to the 30-minute gate");a=p.parse_args()
 root=a.site.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 def dump(n,v):(out/n).write_text(json.dumps(v,indent=2)+"\n")
 build=json.loads((root/"build.json").read_text());scene=json.loads((root/"scene.json").read_text());tour=json.loads((root/"city-tour.json").read_text())
 assert build["canonicalWorld"] is False and scene["releaseCandidate"] is True and hashlib.sha256((root/"city-tour.json").read_bytes()).hexdigest()==scene["tourSha256"]
 assert tour["contextId"]==build["contextId"] and tour["sourceCitySha256"]==build["citySha256"]
 for k,h in build["assets"].items():assert hashlib.sha256((root/k).read_bytes()).hexdigest()==h,k
 server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f"http://127.0.0.1:{server.server_port}/"
 errors=[];external=[];performance=[];seen=set();physical_distance=0;last=None;last_tick=-1;last_capture=0;start_wall=None;loops=0;all_points=0
 try:
  with sync_playwright() as pw:
   opts={"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]} if a.browser=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}}
   browser=getattr(pw,a.browser).launch(**opts)
   ctx=browser.new_context(viewport={"width":1280,"height":720},record_video_dir=str(out/"video"),record_video_size={"width":960,"height":540})
   page=ctx.new_page();page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:external.append(r.url) if not r.url.startswith(url) and not r.url.startswith("blob:") else None)
   snap=lambda:page.evaluate("STRATA_S1_QA()")
   def collect(cp,s,hit):
    nonlocal physical_distance,last,last_tick,last_capture,all_points
    all_points+=1
    trace=page.evaluate("STRATA_S1_TRACE(512)")
    assert not trace["overflow"],"Physical trace overflow"
    samples=[q for q in trace["samples"] if q["tick"]>last_tick]
    if last_tick>=0 and samples:assert trace["samples"][0]["tick"]<=last_tick+20,"Lost physical evidence"
    with (out/"physical.jsonl").open("a") as f:
     for q in samples:
      if last is not None:
       distance=math.dist(last["feet"],q["feet"]);assert distance<=100+20*(q["tick"]-last["tick"]),"Discontinuous physical sample"
       physical_distance+=distance
      last=q;last_tick=q["tick"];seen.add(f'{q["feet"][0]//10000},{q["feet"][2]//10000}');f.write(json.dumps(q)+"\n")
    now=time.monotonic()-start_wall
    if not performance or now-performance[-1]["elapsed"]>=5:
     perf=page.evaluate("STRATA_CITY_PERFORMANCE()");assert perf and perf["frames"]>0
     assert not perf["stream"]["error"]
     horizon=perf["horizon"];assert horizon and not horizon["failures"],horizon
     assert horizon["gpu"]["meshBytes"]+horizon["gpu"]["textureBytes"]<=40000000
     performance.append({"elapsed":now,"tick":s["tick"],"feet":s["feet"],"frames":perf["frames"],"frameMs":perf["frameMs"],"cpuSubmitMs":perf["cpuSubmitMs"],"drawCalls":perf["drawCalls"],"triangles":perf["triangles"],"gpuMeshBytes":perf["gpuMeshBytes"],"gpuAtlasBytes":perf["gpuAtlasBytes"],"horizon":horizon,"stream":perf["stream"],"distanceCm":physical_distance})
     dump("performance.json",performance)
    if now-last_capture>=120:
     page.screenshot(path=str(out/f"exploration-{int(now):04d}.png"));last_capture=now
    if now>=1800 and physical_distance>=100000 and not a.full_tour:raise DurationReached
   try:
    page.goto(url+"?qa=1");page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error')?.textContent)",timeout=120000)
    assert snap()["ready"],page.locator("#menu").inner_text()
    page.locator("#play").click();page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().phase===1")
    start=snap();start_wall=time.monotonic();page.screenshot(path=str(out/"start.png"))
    # Real continuous exploration: stop only after a reached checkpoint, 30 wall minutes and 1 km.
    # Full 16.2 km coverage is separately opt-in, not falsely equated with a 30-minute walk.
    required=set(tour["attachmentChunks"])|set(tour["occupiedChunks"])
    try:
     while time.monotonic()-start_wall<1800 or physical_distance<100000 or (a.full_tour and not required<=seen):
      evidence=[]
      driver.drive_route(page,tour["checkpoints"],snap,lambda _:None,evidence,out,on_checkpoint=collect)
      loops+=1;assert len(evidence)==len(tour["checkpoints"])
      dump("checkpoint-progress.json",{"loops":loops,"points":all_points,"elapsed":time.monotonic()-start_wall,"visited":sorted(seen),"distanceCm":physical_distance})
      assert time.monotonic()-start_wall<4200 or a.full_tour,"Tour exceeded real wall-clock budget"
    except DurationReached:pass
    end=snap();elapsed=time.monotonic()-start_wall
    assert elapsed>=1800 and physical_distance>=100000
    if a.full_tour:assert required<=seen
    assert end["engine"]["recoveries"]==end["engine"]["droppedEvents"]=="0" and end["tick"]>start["tick"]
    assert not errors and not external,(errors,external)
    stream=page.evaluate("STRATA_S1_STREAM()");assert stream["commits"]>=10 and not stream["error"]
    dump("stream-evidence.json",stream);dump("gpu-end.json",page.evaluate("STRATA_S1_GPU_AUDIT()"))
    page.screenshot(path=str(out/"end.png"))
    fps=[(b["frames"]-a["frames"])/(b["elapsed"]-a["elapsed"]) for a,b in zip(performance,performance[1:])]
    ms=sorted(q["frameMs"] for q in performance if q["frameMs"] is not None)
    dump("result.json",{"browser":a.browser,"contextId":build["contextId"],"buildSha256":hashlib.sha256((root/"build.json").read_bytes()).hexdigest(),"elapsedSeconds":elapsed,"physicalDistanceCm":round(physical_distance),"loops":loops,"waypoints":all_points,"visitedChunks":sorted(seen),"occupiedChunksVisited":sorted(set(tour["occupiedChunks"])&seen),"attachmentChunks":tour["attachmentChunks"],"frameSampleCount":len(ms),"sampledFrameMsP50":statistics.median(ms),"sampledFrameMsP95":ms[math.ceil(.95*len(ms))-1],"intervalFpsMedian":statistics.median(fps),"peakNearGpuBytes":max(p["gpuMeshBytes"]+p["gpuAtlasBytes"] for p in performance),"peakHorizonPayloadBytes":max(p["horizon"]["gpu"]["peakBytes"] for p in performance),"start":start,"end":end,"errors":errors,"external":external,"fullTourRequested":a.full_tour,"fullCoveragePass":required<=seen,"realThirtyMinutePass":True})
   finally:
    try:dump("last-state.json",snap());dump("last-performance.json",page.evaluate("STRATA_CITY_PERFORMANCE()"));page.screenshot(path=str(out/"last.png"))
    except Exception:pass
    (out/"ui-status.txt").write_text(page.locator("#menu").inner_text())
    dump("errors.json",errors);ctx.close();browser.close()
 finally:server.shutdown();server.server_close()
if __name__=="__main__":main()
