"""Read the actual failed/green browser archives, no replay or simulated positions."""
import json,sys,zipfile,statistics
from pathlib import Path
for label,root in zip(("chromium","firefox"),map(Path,sys.argv[1:])):
    def load(n):return json.loads((root/n).read_text())
    last=load("last-state.json")
    trace=load("partial-trace.json")["samples"]
    print(label,"last",json.dumps({k:v for k,v in last.items() if k not in ("signed",)}))
    print(label,"physical samples",len(trace),"first",trace[:1],"last",trace[-6:])
    print(label,"files",sorted(p.name for p in root.iterdir()))
    with zipfile.ZipFile(root/"trace.zip") as z:
        events=[]
        for n in z.namelist():
            if n.endswith(".trace"):
                for line in z.read(n).splitlines():
                    try:events.append(json.loads(line))
                    except ValueError:pass
        before={e.get("callId"):e for e in events if e.get("type")=="before"}
        failed=[e for e in events if e.get("type")=="after" and e.get("error")]
        for e in failed[-4:]:
            b=before.get(e.get("callId"),{})
            print(label,"failed call",json.dumps({k:b.get(k) for k in ("apiName","method","params","startTime")}),"end",e.get("endTime"),"error",e.get("error"))
        durations=[e["endTime"]-before[e["callId"]]["startTime"] for e in events if e.get("type")=="after" and e.get("callId") in before and "endTime" in e and before[e["callId"]].get("method")=="evaluateExpression"]
        if durations:print(label,"evaluate count",len(durations),"median ms",statistics.median(durations),"max ms",max(durations))
    if (root/"result.json").exists():
        r=load("result.json")
        print(label,"passed end",json.dumps({k:r["end"][k] for k in ("phase","tick","feet","notes","replicated")}))
