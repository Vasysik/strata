"""Independent same-site checks for the diagnostic alpha; never publish or mark full S1 accepted."""
import json,hashlib,sys
from pathlib import Path
e=Path(sys.argv[1]);site=e/"site";build=json.loads((site/"build.json").read_text())
for name,h in build["assets"].items():assert hashlib.sha256((site/name).read_bytes()).hexdigest()==h,name
for name,h in build["legacy"]["files"].items():assert hashlib.sha256((site/"legacy"/name).read_bytes()).hexdigest()==h,name
for engine in ("chromium","firefox"):
    r=json.loads((e/f"browser-{engine}/result.json").read_text())
    assert r["build"]==build and r["end"]["phase"]==10 and r["end"]["replicated"]==0 and not r["errors"] and not r["external"]
    assert r["end"]["engine"]["recoveries"]==r["end"]["engine"]["droppedEvents"]=="0"
    before=json.loads((e/f"browser-{engine}/gpu-audit-start.json").read_text());after=json.loads((e/f"browser-{engine}/gpu-audit-end.json").read_text())
    assert {k:v for k,v in before.items() if k!="revision"}=={k:v for k,v in after.items() if k!="revision"}
    if build.get("streaming"):
        st=json.loads((e/f"browser-{engine}/stream-evidence.json").read_text())
        assert st["commits"]>=2 and not st["error"] and len(st["proofs"])==st["commits"]
    assert (e/f"browser-{engine}/mouse-drag.json").is_file()
    assert (e/f"browser-{engine}/notebook-reloaded.png").is_file()
(e/"alpha-receipt.json").write_text(json.dumps({"scope":"004-client-regression-not-city-release","world":build["world_id"],"same_package_browsers":["chromium","firefox"],"offline_004_regression":True,"full_s1_accepted":False,"known_limitations":["frozen A04 adapter fmt FAIL","E1 disabled","version and deployment require owner approval"],"assets":build["assets"]},indent=2))
