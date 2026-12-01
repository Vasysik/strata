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
assert re.fullmatch(r"s1-stabilization-[0-9]{3}",pins["candidate"])
(evidence/"candidate-id.txt").write_text(pins["candidate"]+" "+hashlib.sha256(pins_file.read_bytes()).hexdigest()+"\n")
(evidence/"qa-execution.json").write_text(json.dumps({k:os.environ.get(k) for k in ("GITHUB_SHA","GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT","GITHUB_WORKFLOW_SHA")},indent=2))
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
    elif agent=="03":
        paths=["experiments/agent-03","crates/strata-terrain"]
    elif agent=="04":
        paths=["experiments/agent-04","crates/strata-history"]
    else:
        paths=["experiments/agent-"+agent]
    listing=subprocess.check_output(["git","-C",str(repo),"ls-tree","-r",sha,"--",*paths],text=True)
    assert listing and all(line.split()[0] in ("100644","100755") for line in listing.splitlines())
    # git archive contains only tracked paths from the immutable commit.
    p=subprocess.Popen(["git","-C",str(repo),"archive",sha,*paths],stdout=subprocess.PIPE)
    subprocess.run(["tar","-xf","-","-C",str(src)],stdin=p.stdout,check=True)
    p.stdout.close();assert p.wait()==0
assert not any(p.is_symlink() for p in src.rglob("*")), "symlink in subject"
# Base legacy sources are separate from semantic generator closure.
base=pins["base"]
subprocess.run(["git","-C",str(repo),"fetch","--no-tags","--depth=1","origin",base],check=True)
assert subprocess.check_output(["git","-C",str(repo),"rev-parse","FETCH_HEAD"],text=True).strip()==base
p=subprocess.Popen(["git","-C",str(repo),"archive",base,"prototype"],stdout=subprocess.PIPE)
subprocess.run(["tar","-xf","-","-C",str(src)],stdin=p.stdout,check=True)
p.stdout.close();assert p.wait()==0
target=work/"target";target.mkdir()
env=dict(os.environ,CARGO_TARGET_DIR=str(target),RUSTUP_TOOLCHAIN="1.85.1",CARGO_TERM_COLOR="never")
def cargo(*args):return ["cargo","+1.85.1",*args]
gate("toolchain",["rustc","+1.85.1","-Vv"])
gate("core-locked",cargo("build","--locked","--workspace"),src,env=env)
gate("core-fmt",cargo("fmt","--all","--","--check"),src,env=env)
gate("core-clippy",cargo("clippy","--locked","--workspace","--all-targets","--","-D","warnings"),src,env=env)
gate("nature-tests",cargo("test","--locked","--manifest-path","experiments/agent-03/Cargo.toml"),src,env=env)
gate("nature-lib",cargo("build","--locked","--lib","--manifest-path","experiments/agent-03/Cargo.toml"),src,env=env)
# Compute an exact proposal from real pinned blobs. This is NOT A00 approval.
snapshot=src/"docs/coordination/S1-SOURCES-snapshot-v1.txt"
reviewed=evidence/"reviewed-source-list.txt"
shutil.copyfile(snapshot,evidence/snapshot.name)
def owner(path):
    parts=Path(path).parts
    if parts[0]=="docs":return "00"
    if parts[0]=="experiments":return parts[1][-2:]
    if parts[:2]==("crates","strata-terrain"):return "03"
    if parts[:2]==("crates","strata-history"):return "04"
    return "01"
def semantic(path):
    p=Path(path);parts=p.parts
    if path in ("Cargo.toml","Cargo.lock","rust-toolchain.toml","docs/coordination/C1.md","docs/coordination/S1-PARAMS-v1.txt"):return True
    if parts[0]=="crates":return p.suffix==".rs" or p.name in ("Cargo.toml","Cargo.lock")
    if parts[0]!="experiments" or owner(path) not in ("02","03","04","05","06","07"):return False
    return p.suffix==".rs" or p.name in ("Cargo.toml","Cargo.lock","Cargo.toml.in","Cargo.lock.in","rust-toolchain.toml") or path.endswith("/s1/from_a04.py")
proposal={}
for f in sorted(src.rglob("*")):
    if not f.is_file():continue
    path=f.relative_to(src).as_posix()
    if not semantic(path):continue
    sha=pins["agents"][owner(path)]["sha"]
    blob=subprocess.check_output(["git","-C",str(repo),"rev-parse",sha+":"+path],text=True).strip()
    assert subprocess.check_output(["git","-C",str(repo),"cat-file","blob",blob])==f.read_bytes()
    proposal[path]=(hashlib.sha256(f.read_bytes()).hexdigest(),sha,blob)
ledger=evidence/"proposed-source-snapshot.txt"
ledger.write_text("STRATA-S1-SOURCE-SNAPSHOT-v1\n"+"".join(" ".join((*proposal[path],path))+"\n" for path in sorted(proposal)))
(evidence/"proposed-source-list.txt").write_text("".join(p+"\n" for p in sorted(proposal)))
lines=snapshot.read_text().splitlines();assert lines[0]=="STRATA-S1-SOURCE-SNAPSHOT-v1"
actual={}
for line in lines[1:]:
    digest,sha,blob,path=line.split(" ",3)
    assert re.fullmatch(r"[a-f0-9]{64}",digest)
    assert re.fullmatch(r"[a-f0-9]{40}",sha) and re.fullmatch(r"[a-f0-9]{40}",blob)
    rel=Path(path);assert not rel.is_absolute() and ".." not in rel.parts and path not in actual
    actual[path]=(digest,sha,blob)
mismatches=[{"path":path,"reviewed":actual.get(path),"proposed":proposal.get(path)} for path in sorted(set(actual)|set(proposal)) if actual.get(path)!=proposal.get(path)]
reviewed.write_text("".join(p+"\n" for p in sorted(actual)))
(evidence/"source-review-mismatches.json").write_text(json.dumps(mismatches,indent=2))
state["source-review"]={"status":"fail" if mismatches else "pass","mismatches":len(mismatches),"proposal_sha256":hashlib.sha256(ledger.read_bytes()).hexdigest()}
missing=[]
for role in ("terrain","history","architecture","decay"):
    prefix="crates/strata-"+role+"/"
    if prefix+"Cargo.toml" not in proposal or not any(p.startswith(prefix+"src/") and p.endswith(".rs") for p in proposal):missing.append(role)
state["source-closure"]={"status":"fail" if missing else "pass","missing_roles":missing}
save()
# Local disposable commit records exactly the assembled bytes; never pushed.
subprocess.run(["git","init","-q",str(src)],check=True)
subprocess.run(["git","-C",str(src),"add","-f","--all"],check=True)
subprocess.run(["git","-C",str(src),"-c","user.name=A11 QA","-c","user.email=qa@invalid","-c","commit.gpgsign=false","-c","core.hooksPath=/dev/null","commit","-qm","Immutable staged source snapshot"],check=True,env=dict(os.environ,GIT_AUTHOR_DATE="2026-12-01T00:00:00Z",GIT_COMMITTER_DATE="2026-12-01T00:00:00Z"))
assembled=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
(evidence/"assembled-local-sha.txt").write_text(assembled+"\n")
genesis=evidence/"genesis"
generator=genesis/"generator.txt";params=genesis/"params.txt";manifest=genesis/"manifest.bin"
def rust(source,output,libs,extra=()):
    return ["rustc","+1.85.1","--edition=2021","-L","dependency="+str(target/"debug/deps"),*[f"--extern={lib}={target}/debug/lib{lib}.rlib" for lib in libs],*extra,str(source),"-o",str(output)]
gate("manifest-build",cargo("build","--locked","-p","strata-world","--bin","s1_manifest"),src,requires=("core-locked",),env=env)
gate("manifest-cli", [str(target/"debug/s1_manifest"),"build",str(src),str(reviewed),str(genesis)],requires=("manifest-build","source-review","source-closure","core-fmt","core-clippy"))
gate("manifest", [str(target/"debug/s1_manifest"),"verify",str(src),str(reviewed),str(genesis)],requires=("manifest-cli",))
# Call producer-owned APIs, preserving upstream errors and exact same-world files.
a03=src/"experiments/agent-03"
a04=src/"experiments/agent-04"
a05=src/"experiments/agent-05/s1"
a06=src/"experiments/agent-06"
a02=src/"experiments/agent-02"
a07=src/"experiments/agent-07"
a10=src/"experiments/agent-10"
adapter=target/"debug/libstrata_a03_c1.rlib"
libs=["strata_core","strata_math","strata_world","strata_a03_terrain"]
gate("nature-adapter",rust(a03/"integration/lib.rs",adapter,libs,("--crate-type","rlib","--crate-name","strata_a03_c1","-D","warnings")),requires=("core-locked","nature-lib"))
gate("nature-probe-build",rust(qa/"s1_nature.rs",work/"natural-probe",libs+["strata_a03_c1"],("-C","opt-level=2")),requires=("nature-adapter",))
gate("natural-seam",["/usr/bin/time","-v",str(work/"natural-probe"),str(manifest),str(evidence)],requires=("manifest","nature-probe-build"))
# A04 needs A01 membership and committed lock. Check actual package independently.
gate("terrain-crate",cargo("test","--locked","-p","strata-terrain"),src,requires=("core-locked",),env=env)
gate("history-crate",cargo("test","--locked","-p","strata-history"),src,requires=("core-locked",),env=env)
records=evidence/"history"
gate("history",["bash",str(a04/"s1/build.sh"),str(records),str(genesis),str(src),str(reviewed)],src,requires=("manifest","natural-seam","history-crate"),env=env)
graph=records/"history.json"
gate("history-browser",[sys.executable,str(a04/"s1/browser_smoke.py"),str(records)],requires=("history",))
gate("records-probe-build",rust(qa/"s1_records.rs",work/"records-probe",["strata_core","strata_world"]),requires=("core-locked",))
gate("parcel",[str(work/"records-probe"),"history",str(manifest),str(records)],requires=("history","records-probe-build"),stdout=evidence/"record-hashes.tsv")
# A03's check.sh currently insists on an exact A01 checkout, not a local assembly.
# Preserve that check. No rewrites of the producer script or its expected SHA.
a01_checkout=work/"a01-checkout"
gate("a01-checkout",["git","-C",str(repo),"worktree","add","--detach",str(a01_checkout),pins["agents"]["01"]["sha"]])
terrain=evidence/"terrain"
gate("engineered-terrain",["bash",str(a03/"integration/check.sh"),str(a01_checkout),str(manifest),str(generator),str(params),str(records/"handoff.json"),str(terrain)],requires=("parcel","a01-checkout"),env=dict(env,S1_ASSEMBLED_ROOT=str(src),S1_REVIEWED_LIST=str(reviewed)))
# Validate exact source build separately from generation (still red on missing types).
gate("building-build",cargo("build","--locked","--manifest-path",str(a05/"Cargo.toml")),src,requires=("core-locked",),env=env)
gate("building-fmt",cargo("fmt","--manifest-path",str(a05/"Cargo.toml"),"--","--check"),src,env=env)
gate("building-clippy",cargo("clippy","--locked","--manifest-path",str(a05/"Cargo.toml"),"--all-targets","--","-D","warnings"),src,env=env)
gate("building-tests",cargo("test","--locked","--manifest-path",str(a05/"Cargo.toml")),src,env=env)
building=evidence/"building"
# A05 pinned bridge consumes the official canonical artifact names.
if state["manifest"]["status"]=="pass":
    assert generator.name=="generator.txt" and params.name=="params.txt"
    # The pinned producer now consumes canonical filenames; no aliases.
gate("building-route",[sys.executable,str(a05/"from_a04.py"),str(records),"--manifest-dir",str(genesis),"--terrain",str(terrain),"--out",str(building)],src,requires=("engineered-terrain","building-build","building-fmt","building-clippy","building-tests"),env=env)
gate("building-canonical",[str(work/"records-probe"),"building",str(manifest),str(records),str(building)],requires=("building-route","records-probe-build"),stdout=evidence/"building-hash.tsv")
gate("material-bridge",["bash",str(a06/"integration/build-seed.sh"),str(src),str(work/"a06-bridge")],requires=("core-locked",),env=env)
gate("material-query-build",rust(qa/"s1_material_query.rs",work/"material-query",libs+["strata_a03_c1"],("-C","opt-level=2")),requires=("nature-adapter",))
gate("material-query",[str(work/"material-query"),str(manifest),str(records/"selected-parcel.bin"),str(evidence/"selected-terrain-query.bin")],requires=("parcel","material-query-build"))
materials=evidence/"materials"
# Resolve graph and tiles from actual producer catalog, not filename assumptions.
if all(state[k]["status"]=="pass" for k in ("parcel","building-canonical","material-bridge","material-query")):
    try:
        index=json.loads((records/"records.json").read_text())
        doc=json.loads(graph.read_text())
        selected=next(p for p in doc["epochs"][-1]["parcels"] if p["id"]==index["selected_parcel"])
        history_record=records/next(x["file"] for x in index["graphs"] if x["region"]==selected["region"])
        handoff=json.loads((records/"handoff.json").read_text())
        tiles=[records/f'tile-{x["chunk"][0]}-{x["chunk"][1]}-1.bin' for x in handoff["engineered_tiles"]]
        gate("materials",[sys.executable,str(a06/"integration/build_package.py"),str(graph),str(records/"handoff.json"),str(building/"building.c1"),str(evidence/"selected-terrain-query.bin"),str(records/"selected-parcel.bin"),str(history_record),str(manifest),str(generator),str(params),str(work/"a06-bridge/visual-seed"),str(materials),"--exposure","850","--tiles",*map(str,tiles)],a06,env=env)
    except Exception as e:
        state["materials"]={"status":"fail","error":str(e)};save()
else:gate("materials",requires=("parcel","building-canonical","material-bridge","material-query"))
render=evidence/"renderer"
gate("renderer-package",[sys.executable,str(a02/"stage_s1.py"),str(manifest),str(generator),str(params),str(records/"handoff.json"),str(terrain),str(building),str(materials),str(render)],a02,requires=("materials","engineered-terrain"),env=env)
# Run real HTTP renderer smoke with screenshots and metrics.
if state["renderer-package"]["status"]=="pass":
    with (evidence/"renderer-http.log").open("w") as log:
        server=subprocess.Popen([sys.executable,"-m","http.server","8082","--bind","127.0.0.1","--directory",str(render)],stdout=log,stderr=log)
        try:
            gate("renderer-http",["bash","-c","for i in {1..20}; do curl -fsS http://127.0.0.1:8082/ >/dev/null && exit 0; sleep 1; done; exit 1"])
            gate("renderer-browser",[sys.executable,str(a02/"s1_smoke.py"),"http://127.0.0.1:8082/",str(evidence/"renderer-browser")],requires=("renderer-http",))
        finally:server.terminate();server.wait()
else:gate("renderer-browser",requires=("renderer-package",))
gate("physics-wasm",cargo("build","--locked","--release","--lib","--target","wasm32-unknown-unknown","--manifest-path",str(a07/"Cargo.toml")),src,env=env)
wasm=target/"wasm32-unknown-unknown/release/strata_a07_controller.wasm"
# A07 Node route uses A05's real scene and native source catalog. This does
# not prove actual GPU upload equality; keep that separate in A10 smoke.
gate("continuous-route",["node",str(a07/"web/s1-route.mjs"),str(wasm),str(building/"physics-scene.json"),str(building/"renderer-sources-native.json"),str(building/"route.json"),str(evidence/"physics-route")],requires=("building-route","physics-wasm"))
gate("a10-projector",rust(a10/"s1-project.rs",work/"s1-project",["strata_core","strata_math","strata_world"],("-D","warnings",)),requires=("core-locked",))
producers=evidence/"producers.json"
producers.write_text(json.dumps({"A"+k:v["sha"] for k,v in pins["agents"].items() if "01"<=k<="07"},indent=2))
a10producer=work/"a10-producer";site=evidence/"s1-browser"
if all(state[k]["status"]=="pass" for k in ("renderer-package","materials","parcel","continuous-route","a10-projector")):
    gate("a10-prepare",[sys.executable,str(a10/"prepare-s1.py"),str(manifest),str(generator),str(params),str(render),str(building),str(records/"selected-parcel.bin"),str(history_record),str(graph),str(records/"handoff.json"),str(materials),str(work/"s1-project"),str(a07/"web/scene.mjs"),str(wasm),str(producers),str(a10producer)],a10,env=env)
else:gate("a10-prepare",requires=("renderer-package","materials","parcel","continuous-route","a10-projector"))
gate("browser-package",["node",str(a10/"stage-s1.mjs"),str(a10producer),str(site)],src,requires=("a10-prepare",))
# A10 requires a measured keyboard/mouse replay for this exact route. A07's
# controller-waypoint CSV is not a browser input sequence; never fabricate it.
route_inputs=building/"route-inputs.json"
for browser in ("chromium","firefox"):
    if state["browser-package"]["status"]=="pass" and route_inputs.is_file():
        gate("browser-route-"+browser,[sys.executable,str(a10/"s1-smoke.py"),str(site),str(route_inputs),str(evidence/("browser-"+browser)),"--browser",browser],requires=("browser-package","renderer-browser","continuous-route"))
    else:
        gate("browser-route-"+browser,requires=("browser-package",))
        if state["browser-package"]["status"]=="pass":
            state["browser-route-"+browser]["reason"]="exact producer physical browser input replay missing; A10/A07 must derive and verify it"
offline=all(g["status"]=="pass" for g in state.values())
state["scope"]={"status":"pass" if offline else "blocked","offline_accepted":offline,"connected_accepted":False,"reason":"connected acceptance separately requires A08/A09"}

save()
(evidence/"hashes.json").write_text(json.dumps({p.relative_to(evidence).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in evidence.rglob("*") if p.is_file() and p.name!="hashes.json"},indent=2))
print(json.dumps(state,indent=2))
sys.exit(0 if all(x["status"]=="pass" for x in state.values()) else 1)
