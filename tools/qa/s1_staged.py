"""Fail-closed, read-only S1 assembly. No fixture substitution or public deploy."""
import csv
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

pins_file, work, evidence=map(lambda p:Path(p).resolve(),sys.argv[1:])
pins=json.loads(pins_file.read_text())
assert pins["repository"]=="Vasysik/strata" and pins["toolchain"]=="1.85.1"
qa=Path(__file__).resolve().parent
evidence.mkdir(parents=True,exist_ok=True)
work.mkdir(parents=True,exist_ok=False)
shutil.copyfile(pins_file,evidence/"pins.json")
state={}
def save():
    (evidence/"gates.json").write_text(json.dumps(state,indent=2))
def gate(name,cmd=None,cwd=None,requires=(),stdout=None,env=None):
    if any(state.get(x,{}).get("status")!="pass" for x in requires):
        state[name]={"status":"blocked","requires":list(requires)};save();return False
    if cmd is None:
        state[name]={"status":"blocked","reason":"producer does not yet expose the required same-world artifact/API"};save();return False
    t=time.monotonic()
    with (evidence/(name+".log")).open("w") as log:
        log.write(repr(cmd)+"\n");log.flush()
        try:
            if stdout:
                with Path(stdout).open("w") as output:
                    rc=subprocess.run(cmd,cwd=cwd,env=env,stdout=output,stderr=log,timeout=900).returncode
            else:
                rc=subprocess.run(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=900).returncode
        except (OSError,subprocess.TimeoutExpired) as e:
            log.write(str(e));rc=1
    state[name]={"status":"pass" if rc==0 else "fail","exit":rc,"elapsed_s":round(time.monotonic()-t,3)}
    save()
    return rc==0

repo=work/"objects"
subprocess.run(["git","init","-q",str(repo)],check=True)
subprocess.run(["git","-C",str(repo),"remote","add","origin","https://github.com/Vasysik/strata.git"],check=True)
src=work/"source";src.mkdir()
# Export only explicitly owned paths; never merge/checkout other branches or run their workflows.
for agent,entry in sorted(pins["agents"].items()):
    sha=entry["sha"]
    assert re.fullmatch(r"[a-f0-9]{40}",sha)
    subprocess.run(["git","-C",str(repo),"fetch","--no-tags","--depth=1","origin",sha],check=True)
    assert subprocess.check_output(["git","-C",str(repo),"rev-parse","FETCH_HEAD"],text=True).strip()==sha
    if agent=="01":
        paths=["Cargo.toml","Cargo.lock","rust-toolchain.toml","crates","experiments/agent-01"]
    elif agent=="00":
        paths=["docs/coordination","experiments/agent-00"]
    else:
        paths=["experiments/agent-"+agent]
    listing=subprocess.check_output(["git","-C",str(repo),"ls-tree","-r",sha,"--",*paths],text=True)
    assert listing and all(line.split()[0] in ("100644","100755") for line in listing.splitlines())
    # git archive contains only tracked paths from the immutable commit.
    p=subprocess.Popen(["git","-C",str(repo),"archive",sha,*paths],stdout=subprocess.PIPE)
    subprocess.run(["tar","-xf","-","-C",str(src)],stdin=p.stdout,check=True)
    p.stdout.close();assert p.wait()==0
assert not any(p.is_symlink() for p in src.rglob("*")), "symlink in subject"
target=work/"target";target.mkdir()
env=dict(os.environ,CARGO_TARGET_DIR=str(target),RUSTUP_TOOLCHAIN="1.85.1",CARGO_TERM_COLOR="never")
def cargo(*args):return ["cargo","+1.85.1",*args]
gate("toolchain",["rustc","+1.85.1","-Vv"])
gate("core-locked",cargo("build","--locked","--workspace"),src,env=env)
gate("core-fmt",cargo("fmt","--all","--","--check"),src,env=env)
gate("core-clippy",cargo("clippy","--locked","--workspace","--all-targets","--","-D","warnings"),src,env=env)
gate("nature-tests",cargo("test","--locked","--manifest-path","experiments/agent-03/Cargo.toml"),src,env=env)
gate("nature-lib",cargo("build","--locked","--lib","--manifest-path","experiments/agent-03/Cargo.toml"),src,env=env)
# The previous QA-only genesis is no longer an acceptance input.
# A00 owns the source snapshot; A01 alone creates and verifies the genesis.
snapshot=src/"docs/coordination/S1-SOURCES-snapshot-v1.txt"
reviewed=evidence/"reviewed-source-list.txt"
shutil.copyfile(snapshot,evidence/snapshot.name)
lines=snapshot.read_text().splitlines()
assert lines[0]=="STRATA-S1-SOURCE-SNAPSHOT-v1"
paths=[]; mismatches=[]
for line in lines[1:]:
    digest,sha,blob,path=line.split(" ",3)
    assert re.fullmatch(r"[a-f0-9]{64}",digest)
    assert re.fullmatch(r"[a-f0-9]{40}",sha) and re.fullmatch(r"[a-f0-9]{40}",blob)
    rel=Path(path)
    assert not rel.is_absolute() and ".." not in rel.parts
    paths.append(path)
    owner=rel.parts[1][-2:] if rel.parts[0]=="experiments" else ("00" if rel.parts[0]=="docs" else "01")
    f=src/rel
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=digest or pins["agents"].get(owner,{}).get("sha")!=sha:
        mismatches.append({"path":path,"reviewed_sha":sha,"staged_sha":pins["agents"].get(owner,{}).get("sha")})
assert len(set(paths))==len(paths)
reviewed.write_text("".join(p+"\n" for p in sorted(paths)))
(evidence/"source-review-mismatches.json").write_text(json.dumps(mismatches,indent=2))
state["source-review"]={"status":"fail" if mismatches else "pass","mismatches":len(mismatches)}
save()
# Local disposable commit records exactly the assembled bytes; never pushed.
subprocess.run(["git","init","-q",str(src)],check=True)
subprocess.run(["git","-C",str(src),"add","-f","--all"],check=True)
subprocess.run(["git","-C",str(src),"-c","user.name=A11 QA","-c","user.email=qa@invalid","-c","commit.gpgsign=false","-c","core.hooksPath=/dev/null","commit","-qm","Immutable staged source snapshot"],check=True)
assembled=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
(evidence/"assembled-local-sha.txt").write_text(assembled+"\n")
genesis=evidence/"genesis"
generator=genesis/"generator.txt";params=genesis/"params.txt";manifest=genesis/"manifest.bin"
def rust(source,output,libs,extra=()):
    return ["rustc","+1.85.1","--edition=2021","-L","dependency="+str(target/"debug/deps"),*[f"--extern={lib}={target}/debug/lib{lib}.rlib" for lib in libs],*extra,str(source),"-o",str(output)]
gate("manifest-build",cargo("build","--locked","-p","strata-world","--bin","s1_manifest"),src,requires=("core-locked",),env=env)
# Run the official CLI even with a stale review to obtain its real rejection.
gate("manifest-cli", [str(target/"debug/s1_manifest"),"build",str(src),str(reviewed),str(genesis)],requires=("manifest-build",))
gate("manifest", [str(target/"debug/s1_manifest"),"verify",str(src),str(reviewed),str(genesis)],requires=("manifest-cli","source-review"))
history=src/"experiments/agent-04/s1/main.rs"
libs=["strata_core","strata_math","strata_world","strata_a03_terrain"]
gate("history-fmt",["rustfmt","+1.85.1","--edition","2021","--check",str(history)])
gate("natural-probe-build",rust(qa/"s1_nature.rs",work/"natural-probe",libs,("-C","opt-level=2")),requires=("manifest","nature-lib"))
gate("natural-seam",["/usr/bin/time","-v",str(work/"natural-probe"),str(manifest),str(evidence)],requires=("natural-probe-build",))
gate("history-build",rust(history,work/"history",libs,("-D","warnings","-C","opt-level=2")),requires=("manifest","nature-lib"))
gate("history-test-build",rust(history,work/"history-tests",libs,("--test","-C","opt-level=2")),requires=("manifest","nature-lib"))
henv=dict(env,S1_MANIFEST=str(manifest),S1_GENERATOR=str(generator),S1_PARAMS=str(params))
gate("history-tests",[str(work/"history-tests")],requires=("history-test-build",),env=henv)
graph=evidence/"history.json"
records=evidence/"records"
gate("history-run",["/usr/bin/time","-v",str(work/"history"),str(manifest),str(generator),str(params),str(records)],requires=("history-build",),stdout=graph)
gate("history-invariants",[sys.executable,str(history.parent/"verify.py"),str(graph)],requires=("history-run",))
gate("records-probe-build",rust(qa/"s1_records.rs",work/"records-probe",["strata_core","strata_world"]),requires=("core-locked",))
gate("canonical-records",[str(work/"records-probe"),"history",str(manifest),str(records)],requires=("history-run","records-probe-build"),stdout=evidence/"record-hashes.tsv")
# The actual graph contains A03 queried natural samples, no authored replacement.
def checked_graph():
    g=json.loads(graph.read_text())
    assert bytes.fromhex(g["manifest"])==manifest.read_bytes()
    assert g["world"]==(genesis/"world-id.txt").read_text().strip()
    assert [f["epoch"] for f in g["epochs"]]==list(range(7))
    assert any(p[0]==0 for p in g["trunk"]["cells"])
    candidates=sorted((p for p in g["epochs"][-1]["parcels"] if p["c1_typology"]==1),key=lambda p:p["id"])
    assert candidates,"no actual panel parcel"
    h=json.loads((records/"handoff.json").read_text())
    assert h["world"]==g["world"] and bytes.fromhex(h["manifest"])==manifest.read_bytes()
    assert (records/"manifest.bin").read_bytes()==manifest.read_bytes()
    p=next(p for p in candidates if p["id"]==h["parcel"])
    assert p["history"]==h["history"] and p["road"]==h["road"] and p["entrance"]==h["entrance"]
    assert h["approach"] and abs(h["approach"][-1][1]-p["entrance"][1])<=5
    assert h["engineered_tiles"] and all(len(t["natural"])==len(t["surface"])==121 and t["step_cm"]==1000 for t in h["engineered_tiles"])
    return g,p
if state["history-run"]["status"]=="pass" and state["canonical-records"]["status"]=="pass":
    try:
        g,p=checked_graph()
        (evidence/"parcel.json").write_text(json.dumps(p,indent=2))
        state["parcel"]={"status":"pass","id":p["id"],"world":g["world"]}
        html=(history.parent/"atlas.template.html").read_text()
        assert "__GRAPH__" in html
        atlas=evidence/"history-atlas";atlas.mkdir()
        (atlas/"index.html").write_text(html.replace("__GRAPH__",json.dumps(g,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c")))
        shutil.copyfile(graph,atlas/"history.json")
    except Exception as e:
        state["parcel"]={"status":"fail","error":str(e)}
else:
    state["parcel"]={"status":"blocked","requires":["history-invariants"]}
save()
gate("history-browser",[sys.executable,str(history.parent/"browser_smoke.py"),str(evidence/"history-atlas")],requires=("parcel",))
a05=src/"experiments/agent-05/s1"
gate("building-build",cargo("build","--locked","--manifest-path",str(a05/"Cargo.toml")),src,requires=("core-locked",),env=env)
building=evidence/"building"
if state["parcel"]["status"]=="pass" and state["building-build"]["status"]=="pass":
    try:
        spec=importlib.util.spec_from_file_location("from_a04",a05/"from_a04.py")
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        fields=next(f for f in module.choose(g) if f[1]==p["id"])
        building.mkdir()
        gate("building-route",cargo("run","--locked","--manifest-path",str(a05/"Cargo.toml"),"--",manifest.read_bytes().hex(),*fields),src,env=dict(env,A05_OUT=str(building)))
    except Exception as e:
        state["building-route"]={"status":"fail","error":str(e)};save()
else:
    gate("building-route",requires=("parcel","building-build"))
# Validate source hash equality on actual producer exports even if physical route failed.
try:
    meta=dict(line.split("=",1) for line in (building/"metadata.txt").read_text().splitlines() if "=" in line)
    source=meta["source_hash"];assert re.fullmatch("[0-9a-f]{64}",source)
    for name in ("colliders-c1.csv","mesh-batches.csv"):
        rows=list(csv.DictReader((building/name).open()));assert rows and all(row["source_hash"]==source for row in rows)
    state["shared-building-source"]={"status":"pass","source_hash":source,"terrain":meta.get("terrain")}
except Exception as e:
    state["shared-building-source"]={"status":"blocked" if not building.exists() else "fail","error":str(e)}
save()
gate("building-canonical",[str(work/"records-probe"),"building",str(manifest),str(records),str(building)],requires=("shared-building-source","parcel","records-probe-build"),stdout=evidence/"building-hash.tsv")
a06=src/"experiments/agent-06"
if state["building-canonical"]["status"]=="pass":
    seed=(evidence/"building-hash.tsv").read_text().splitlines()[-1].split("\t")[-1]
    gate("matched-material-review",[sys.executable,"gallery.py",str(graph),str(building),str(evidence/"materials"),"--c1","--moisture","750","--exposure","850","--seed",seed],a06,requires=("building-canonical",),env=env)
else:
    gate("matched-material-review",requires=("building-canonical",))
gate("material-browser",[sys.executable,"capture_gallery.py",str(evidence/"materials/index.html"),str(evidence/"materials/screens")],a06,requires=("matched-material-review",))
# No fixture promotion: explicit missing real engineered terrain export, same tiles in renderer/physics,
# approved visual seed, continuous return/seam route and composed A10 package are hard blockers.
for name in ("engineered-terrain-consumed-by-both","actual-climate-and-acoustic-mapping","renderer-physics-terrain-match","continuous-roundtrip-route","s1-browser-package"):
    gate(name)
state["scope"]={"status":"blocked","reason":"No full shared S1 route or publishable game; official manifest and reviewed source required"}
save()
(evidence/"hashes.json").write_text(json.dumps({p.relative_to(evidence).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in evidence.rglob("*") if p.is_file() and p.name!="hashes.json"},indent=2))
print(json.dumps(state,indent=2))
sys.exit(0 if all(x["status"]=="pass" for x in state.values()) else 1)
