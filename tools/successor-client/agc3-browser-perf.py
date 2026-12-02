"""Independent exact AGC3 browser route timing; real mouse/keyboard, no physics writes."""
import argparse
import json
import math
import statistics
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from agc3_perf_instrument import route_profile

STATIONS=[[-101250,48750],[-97250,49750],[-94750,49250],[-88750,43750]]
EXPECT=[[-11,-10],[-10,-9],[-9,-10],[-10,-11]]


def percent(rows):
    if not rows:
        return {"n":0}
    seq=sorted(rows)
    def p(q):
        return seq[max(0,math.ceil(q*len(seq))-1)]
    return {"n":len(seq), "p50Ms":p(.5), "p95Ms":p(.95), "p99Ms":p(.99), "maxMs":seq[-1],
            "over50":sum(t>50 for t in seq),"over100":sum(t>100 for t in seq),
            "over250":sum(t>250 for t in seq),"over1000":sum(t>1000 for t in seq)}


def analyse(probe, source):
    frames=[r for r in probe["frames"] if r["active"] and r["phase"].startswith("walk-")]
    resources=[r for r in probe["resources"] if "/successor-input/agc3/" in r["name"]]
    timings=[r for r in source if r["kind"]=="parcel" and r["status"]=="ok"]
    keys=[r["delayMs"] for r in probe["keys"] if "delayMs" in r]
    phase={k:percent([r["delta"] for r in frames if r["phase"]==k]) for k in sorted({r["phase"] for r in frames})}
    soft=[]
    transitions=probe["windows"]
    for i,r in enumerate(transitions):
        if r["requested"] is None:
            continue
        prev=transitions[i-1] if i else {}
        if prev.get("requested")==r["requested"] or r.get("prepared")==r["requested"]:
            continue
        next_ready=next((p for p in transitions[i+1:] if p["prepared"]==r["requested"] or p["windowWest"]==r["requested"]),None)
        next_seal=next((p for p in transitions[i+1:] if p["windowWest"]==r["requested"]),None)
        soft.append({"source":r["windowWest"],"target":r["requested"],"observedRequested":r["at"],
                     "observedReadyDeltaMs":None if next_ready is None else next_ready["at"]-r["at"],
                     "observedSealDeltaMs":None if next_seal is None else next_seal["at"]-r["at"]})
    big=[]
    origin=probe["meta"]["timeOrigin"]
    def overlaps(a,b,c,d):
        return min(b,d)>max(a,c)
    for f in sorted(frames,key=lambda x:x["delta"],reverse=True)[:25]:
        a,b=f["start"],f["end"]
        g=[x for x in probe["webgl"] if overlaps(a,b,x["start"],x["start"]+x["duration"])]
        rt=[x for x in resources if overlaps(a,b,x["start"],x["responseEnd"])]
        py=[x for x in timings if overlaps(a,b,x["epochStartMs"]-origin,x["epochStartMs"]-origin+x["durationMs"])]
        js=[x for x in probe["tasks"] if overlaps(a,b,x["start"],x["start"]+x["duration"])]
        big.append({**f,"webGlCpuCallOverlap":g,"resourcesInFlight":len(rt),
                    "sourceGeneratorInFlight":len(py),"longTasks":js})
    stalling=[]
    for item in probe["observed"]:
        if not item["phase"].startswith("walk-"):
            continue
        if stalling and stalling[-1]["phase"]==item["phase"] and stalling[-1]["feet"]==item["feet"]:
            stalling[-1]["end"]=item["at"]
            stalling[-1]["blocked"] |= bool(item["blocked"])
        else:
            stalling.append({"phase":item["phase"],"feet":item["feet"],"start":item["at"],"end":item["at"],"blocked":bool(item["blocked"])})
    stalling.sort(key=lambda x:x["end"]-x["start"], reverse=True)
    direct=probe.get("spans",[])
    groups={}
    for span in direct:
        groups.setdefault(span["name"],[]).append(span["duration"])
    scopes=[]
    for a in direct:
        if a["name"]!="window.atomicPublication":
            continue
        children=[x for x in direct if a["start"]<=x["start"] and x["end"]<=a["end"]
                  and x["name"]!="window.atomicPublication"]
        scopes.append({**a,"components":[{"name":x["name"],"duration":x["duration"]} for x in children]})
    for item in big:
        a,b=item["start"],item["end"]
        item["directTimingOverlap"]=[{"name":x["name"],"duration":x["duration"],"detail":x["detail"]}
            for x in direct if overlaps(a,b,x["start"],x["end"])]
    spans_with_gl=[]
    for s in direct:
        if s["name"]!="window.rendererPrepareAndReadback":
            continue
        own=[g for g in probe["webgl"] if overlaps(s["start"],s["end"],g["start"],g["start"]+g["duration"])]
        upload=sum(g["duration"] for g in own if g["name"] in ("bufferData","bufferSubData"))
        readback=sum(g["duration"] for g in own if g["name"] in ("getBufferSubData","readPixels"))
        spans_with_gl.append({"west":s["detail"].get("west"),"rendererWallMs":s["duration"],
            "instrumentedUploadCpuMs":upload,"instrumentedReadbackCpuMs":readback,
            "longestInstrumentedCallMs":max((g["duration"] for g in own),default=0)})
    return {"directCallStats":{k:percent(v) for k,v in sorted(groups.items())},
            "atomicPublicationSpans":scopes,"rendererPrepareMeasuredGl":spans_with_gl,
            "visibleWalkRafGaps":percent([r["delta"] for r in frames]),"byPhase":phase,
            "longestIntervals":big,"inputToFirstObservedMotion":percent(keys),
            "inputCensored":len(probe["keys"])-len(keys),"windowSamplesApprox125ms":soft,
            "parcelResponseWall":percent([x["responseEnd"]-x["start"] for x in resources]),
            "parcelRequestToResponseStart":percent([x["responseStart"]-x["request"] for x in resources if x["request"]>0]),
            "serverParcelGeneration":percent([x["generatorMs"] for x in timings if x["generatorMs"] is not None]),
            "serverParcelGenerationAndBinding":percent([x["durationMs"] for x in timings]),
            "webGlSynchronousCpuCalls":percent([r["duration"] for r in probe["webgl"] if r["phase"].startswith("walk-")]),
            "longestObservedStationaryRuns":stalling[:12],
            "remarks":["rAF scheduling gaps are not physical monitor latency.",
                       "Input timing is key-handler to first observed physical displacement, sampled with rAF.",
                       "WebGL timings are instrumented synchronous CPU calls, not GPU execution or presentation.",
                       "Temporal overlap is evidence, not root-cause attribution."]}


def run(args):
    url=urlsplit(args.url)
    assert url.scheme=="http" and url.hostname in ("127.0.0.1","localhost") and not url.query
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    def save(name,obj):
        (out/(name+".json")).write_text(json.dumps(obj,indent=2),encoding="utf-8")
    with sync_playwright() as pw:
        opts=({"args":["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]}
              if args.browser=="chromium" else {"headless":False,"firefox_user_prefs":{"webgl.force-enabled":True}})
        browser=getattr(pw,args.browser).launch(**opts)
        context=browser.new_context(viewport={"width":1280,"height":800})
        context.add_init_script(path=str(Path(__file__).with_name("agc3-perf-probe.js")))
        page=context.new_page()
        instrumented={}
        route_profile(page,instrumented)
        errors=[];bad=[];stations=[];failed=None
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("response",lambda r:bad.append([r.status,r.url]) if r.status>=400 else None)
        snap=lambda:page.evaluate("STRATA_S1_QA()")
        mark=lambda x:page.evaluate("(p)=>__AGC3_PERF_PROBE.mark(p)",x)
        def steer(target):
            def wrap(a):return (a+18000)%36000-18000
            for _ in range(10):
                q=snap()
                vx,vz=target[0]-q["feet"][0],target[1]-q["feet"][2]
                if math.hypot(vx,vz)<80:return
                goal=round(math.degrees(math.atan2(vx,-vz))*100)
                diff=wrap(goal-q["engine"]["yawCd"])
                if abs(diff)<=24:return
                dx=max(-288,min(288,round(diff/16)))
                if not dx:return
                before=q["engine"]["yawCd"]
                page.mouse.move(632,365);page.mouse.down()
                try:page.mouse.move(632+dx,365,steps=8)
                finally:page.mouse.up()
                page.wait_for_function("(p)=>STRATA_S1_QA().engine.yawCd!==p",arg=before,timeout=10000)
            raise AssertionError("real drag could not reach requested heading")
        def walk(from_,target,label):
            mark("steer-"+label)
            steer(target)
            q=snap();initial=q["feet"]
            vx,vz=target[0]-initial[0],target[1]-initial[2]
            length=math.hypot(vx,vz)
            if length<80:raise AssertionError("route station already reached before movement")
            direction=[vx/length,vz/length]
            mark("walk-"+label)
            page.keyboard.down("w")
            try:
                page.wait_for_function("""([tx,tz,dx,dz])=>{
                    const q=STRATA_S1_QA(),p=q.feet;if(!q.playing||!p)return false;
                    const sx=tx-p[0],sz=tz-p[2];return sx*dx+sz*dz<=85;
                }""",arg=[*target,*direction],polling=80,timeout=120000)
            finally:
                page.keyboard.up("w")
            q=snap()
            residual=math.hypot(q["feet"][0]-target[0],q["feet"][2]-target[1])
            assert residual<=145,(label,residual,q["feet"],target)
            assert q["engine"]["grounded"] and q["engine"]["recoveries"]=="0"
            stations.append({"label":label,"feet":q["feet"],"tick":q["tick"],"window":q["engine"]["windowWest"],
                             "stationErrorCm":residual})
        try:
            page.goto(args.url+"?world=dev-successor&qa=1&approach=core")
            page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error').textContent)",timeout=180000)
            assert snap()["ready"],page.locator("#error").inner_text()
            page.locator("[data-tab=settings]").click();page.locator("#dragLook").check()
            page.locator("#settings-form button[type=submit], #settings-form button:not([type])").last.click()
            page.locator("#play").click()
            page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine?.frames>1",timeout=25000)
            q=snap()
            stations.append({"label":"start","feet":q["feet"],"tick":q["tick"],"window":q["engine"]["windowWest"]})
            for i in range(1,len(STATIONS)):walk(STATIONS[i-1],STATIONS[i],f"forward-{i}")
            for i in range(len(STATIONS)-2,-1,-1):walk(STATIONS[i+1],STATIONS[i],f"return-{i}")
            mark("finished")
            transfer=page.evaluate("STRATA_S1_STREAM()")
            save("transfers",transfer)
            assert [[r["from"],r["to"]] for r in transfer["transfers"]]==EXPECT,transfer
            assert all(r["exactPose"] and r["poseBefore"]==r["poseAfter"] for r in transfer["transfers"]),transfer
            assert not errors and not bad,(errors,bad)
            assert instrumented.get('originalSha256'),'exact source instrumentation was not applied'
        except Exception as e:
            import traceback
            failed=traceback.format_exc()
            print(f"FAIL actual AGC3 route/perf {args.browser}: {e}",flush=True)
        finally:
            probe=page.evaluate("__AGC3_PERF_PROBE.read()")
            src=[json.loads(line) for line in args.server_profile.read_text().splitlines()] if args.server_profile.exists() else []
            info={}
            try:info["cpuModel"]=next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("model name"))
            except Exception:pass
            info.update({"browser":args.browser,"browserVersion":browser.version,"softwareWebGL":True,"viewport":[1280,800]})
            if not failed:
                keys=[x["name"] for x in probe["spans"]]
                if keys.count("a07.prepare")!=5 or keys.count("window.atomicPublication")!=4:
                    failed=f"missing direct timing: prepares={keys.count('a07.prepare')}, seals={keys.count('window.atomicPublication')}"
            result={"status":"FAIL" if failed else "PASS","runner":info,"instrumentation":instrumented,"stations":stations,"failure":failed,
                    "pageErrors":errors,"badResponses":bad,"analysis":analyse(probe,src)}
            save("probe",probe);save("summary",result)
            context.close();browser.close()
            print(json.dumps(result,indent=2),flush=True)
    if failed:raise SystemExit(1)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("url");p.add_argument("out",type=Path)
    p.add_argument("server_profile",type=Path);p.add_argument("--browser",choices=["chromium","firefox"],required=True);run(p.parse_args())
