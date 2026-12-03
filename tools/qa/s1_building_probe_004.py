"""004 data-only continuation: verify preserved actual building and diagnose A07 Bounds; no regeneration."""
import csv
import difflib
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

pins_file, work, evidence, upstream=map(lambda p:Path(p).resolve(),sys.argv[1:])
pins=json.loads(pins_file.read_text())
assert pins["repository"]=="Vasysik/strata" and pins["toolchain"]=="1.85.1"
assert pins["candidate"]=="s1-stabilization-004" and pins["review_only"] is False
assert "CARGO_PROFILE_RELEASE_LTO" not in os.environ, "global LTO override forbidden"
qa=Path(__file__).resolve().parent
evidence.mkdir(parents=True,exist_ok=True)
work.mkdir(parents=True,exist_ok=False)
shutil.copyfile(pins_file,evidence/"pins.json")
assert re.fullmatch(r"s1-stabilization-[0-9]{3}(?:-review)?",pins["candidate"])
(evidence/"candidate-id.txt").write_text(pins["candidate"]+" "+hashlib.sha256(pins_file.read_bytes()).hexdigest()+"\n")
(evidence/"qa-execution.json").write_text(json.dumps({k:os.environ.get(k) for k in ("GITHUB_SHA","GITHUB_RUN_ID","GITHUB_RUN_ATTEMPT","GITHUB_WORKFLOW_SHA")},indent=2))
state={}
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
FROZEN_WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
FROZEN_HEAD="e0e1be89c3f4370e21d7dea43828210af04c0fd0"
def tree_bytes(root):
    assert root.is_dir()
    assert not any(p.is_symlink() for p in root.rglob("*"))
    return {p.relative_to(root).as_posix():digest(p) for p in root.rglob("*") if p.is_file()}
assert digest(upstream/"hashes.json")=="52ff06c81fc809236ccc3ba14ed47b36f5324b56b846fb3c30c35f87c0ef7a21"
hashes=json.loads((upstream/"hashes.json").read_text())
actual=tree_bytes(upstream)
assert len(hashes)==240 and set(actual)==set(hashes)|{"hashes.json"}
assert all(actual[k]==v for k,v in hashes.items())
assert (upstream/"pins.json").read_bytes()==pins_file.read_bytes()
previous=json.loads((upstream/"gates.json").read_text())
assert previous["history"]["status"]=="fail" and previous["building-route"]["status"]=="fail"
assert previous["history-data"]["strict"]["adapter-fmt"]=="1"
for key in ("manifest","natural-seam","history-data","history-nature-parity","history-browser","parcel","parcel-receipt-parity","material-query-match","engineered-terrain","engineered-byte-parity"):
    assert previous[key]["status"]=="pass",key
assert (upstream/"genesis/world-id.txt").read_text().strip()==FROZEN_WORLD
assert json.loads((upstream/"genesis/build.json").read_text())["commit"]==FROZEN_HEAD
assert digest(upstream/"genesis/manifest.bin")==digest(upstream/"natural/manifest.bin")==digest(upstream/"history/manifest.bin")==digest(upstream/"terrain/manifest.bin")==digest(upstream/"building/manifest.bin")=="78d623e423a654c8272bac3db6e1d980c5a1c2331815655185954d516a10f08d"
assert digest(upstream/"history/selected-parcel.bin")=="2083e5c9b46bafb3542ac65ca33838023b2dc5f427c485c677999c51f26f7acc"
assert (upstream/"building/s1-status.txt").read_text()=="FAIL: Bounds\n"
assert not (upstream/"building/a07-trace.csv").exists()
for folder in ("genesis","natural","history","terrain","building","engineering-execution"):shutil.copytree(upstream/folder,evidence/folder)
for file in ("selected-terrain-query.bin","engineered-parity.json","record-hashes.tsv","record-hash-parity.json","building-route.log","engineered-terrain.log","history.log"):
    shutil.copyfile(upstream/file,evidence/file)
natural_hashes=tree_bytes(upstream/"natural")
history_nature=tree_bytes(upstream/"history/diagnostics/nature")
assert len(natural_hashes)==12 and sorted(set(history_nature)-set(natural_hashes))==["diagnostics.json"]
assert all(history_nature[k]==v for k,v in natural_hashes.items())
(evidence/"history-nature-parity.json").write_text(json.dumps({"expected":natural_hashes,"observed":history_nature,"mismatches":[],"diagnostic_only_extras":["diagnostics.json"]},indent=2))
shutil.copyfile(upstream/"gates.json",evidence/"upstream-gates.json")
(evidence/"upstream-receipt.json").write_text(json.dumps({"run":46765808070,"artifact":15549667377,"zip_sha256":"18c8ee70a47a4157d58a4aad0f99053408b01315e8b8328c5ddecfe82dc37c1f","hashes_sha256":digest(upstream/"hashes.json"),"verified_files":240,"world_id":FROZEN_WORLD,"files":hashes},indent=2))
state["frozen-inputs"]={"status":"pass","world_id":FROZEN_WORLD,"verified_upstream_files":240}
def save():
    (evidence/"gates.json").write_text(json.dumps(state,indent=2))
def gate(name,cmd=None,cwd=None,requires=(),stdout=None,env=None):
    if any(state.get(x,{}).get("status")!="pass" for x in requires):
        state[name]={"status":"blocked","requires":list(requires)};save();return False
    if cmd is None:
        state[name]={"status":"blocked","reason":"producer does not yet expose the required same-world artifact/API"};save();return False
    if env is not None:
        assert "CARGO_PROFILE_RELEASE_LTO" not in env
    if name in ("material-query-build",):
        assert env is not None
        env=dict(env,CARGO_PROFILE_RELEASE_LTO="false")
        tmp=work/(name+"-tmp")
        tmp.mkdir(exist_ok=False)
        env["TMPDIR"]=str(tmp)
        if name=="material-query-build":assert not (work/"a06-query").exists()
        (evidence/(name+"-environment.json")).write_text(json.dumps({"CARGO_PROFILE_RELEASE_LTO":"false","TMPDIR":str(tmp),"clean_target":True,"scope":name},indent=2))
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
# A00 review metadata is separate from semantic document commits.
# Export explicit ownership paths. A11 itself is the executing harness, not a generator.
def git(*args):
    return subprocess.check_output(["git","-C",str(repo),*args])
def fetch(sha):
    assert re.fullmatch("[a-f0-9]{40}",sha)
    subprocess.run(["git","-C",str(repo),"fetch","--no-tags","--depth=1","origin",sha],check=True)
    assert git("rev-parse","FETCH_HEAD").decode().strip()==sha
def export(sha,paths):
    for path in paths:
        listing=git("ls-tree","-r",sha,"--",path).decode().splitlines()
        if not listing:
            print("Missing owned path:",sha,path,flush=True)
            continue
        assert all(line.split()[0] in ("100644","100755") for line in listing)
        for line in listing:
            meta,name=line.split("\t",1)
            rel=Path(name)
            assert not rel.is_absolute() and ".." not in rel.parts
            assert not (src/rel).exists(),f"overlapping ownership: {name}"
            (src/rel).parent.mkdir(parents=True,exist_ok=True)
            (src/rel).write_bytes(git("cat-file","blob",meta.split()[2]))
            (src/rel).chmod(0o755 if meta.split()[0]=="100755" else 0o644)
fetch(pins["review_ref"])
raw_pins=git("show",pins["review_ref"]+":docs/coordination/"+pins.get("review_pins","S1-FREEZE-PINS.json"))
review=json.loads(raw_pins)
assert review["agents"]==pins["agents"] and review["base"]==pins["base"]
policy=review["source_policy"]
inventory=git("show",pins["review_ref"]+":docs/coordination/"+review["source_policy"]["inventory"])
assert hashlib.sha256(inventory).hexdigest()==review["source_policy"]["inventory_sha256"]
(evidence/"A00-S1-FREEZE-PINS.json").write_bytes(raw_pins)
(evidence/"S1-FREEZE-SOURCES.tsv").write_bytes(inventory)
for agent,entry in sorted(pins["agents"].items()):
    sha=entry["sha"];fetch(sha)
    if agent=="11" and pins.get("review_only",True):continue
    if pins.get("review_only",True):
        paths=list(review["owner_paths"][agent])
        if agent=="00" and "experiments/agent-00" not in paths:paths.append("experiments/agent-00")
        if agent=="01" and "experiments/agent-01" not in paths:paths.append("experiments/agent-01")
    else:
        # Exact reviewed file paths only: no extra unreviewed code or build inputs.
        paths=[row["path"] for row in csv.DictReader(inventory.decode("ascii").splitlines(),delimiter="\t") if row["owner"]==agent]
        assert all(any(p==x or p.startswith(x+"/") for x in review["owner_paths"][agent]) for p in paths)
    export(sha,paths)
assert not any(p.is_symlink() for p in src.rglob("*")), "symlink in subject"
# Base legacy sources are separate from semantic generator closure.
if pins.get("review_only",True):
    base=pins["base"]
    subprocess.run(["git","-C",str(repo),"fetch","--no-tags","--depth=1","origin",base],check=True)
    assert subprocess.check_output(["git","-C",str(repo),"rev-parse","FETCH_HEAD"],text=True).strip()==base
    p=subprocess.Popen(["git","-C",str(repo),"archive",base,"prototype"],stdout=subprocess.PIPE)
    subprocess.run(["tar","-xf","-","-C",str(src)],stdin=p.stdout,check=True)
    p.stdout.close();assert p.wait()==0
target=work/"target";target.mkdir()
if not pins.get("review_only",True):
    for name in ("s1_staged.py","s1_records.rs","s1_nature.rs"):
        assert (qa/name).read_bytes()==(src/"tools/qa"/name).read_bytes(), "executing QA differs from reviewed gate: "+name
    old=(qa/"s1_staged.py").read_text()
    new=Path(__file__).read_text()
    (evidence/"resume-gate.diff").write_text("".join(difflib.unified_diff(old.splitlines(keepends=True),new.splitlines(keepends=True),fromfile="reviewed-s1_staged.py",tofile="s1_building_probe_004.py")))
    (evidence/"resume-executor.json").write_text(json.dumps({"reviewed_qa_sha":pins["agents"]["11"]["sha"],"reviewed_script_sha256":digest(qa/"s1_staged.py"),"resume_script_sha256":digest(Path(__file__)),"workflow_sha":os.environ.get("GITHUB_WORKFLOW_SHA"),"scope":["verify preserved actual BuildingPlan","diagnose actual A07 scene/spawn only; no route acceptance"]},indent=2))
    # The reviewed workspace is authoritative; legacy prototype is not a semantic input.
    assert policy.get("approved_workspace_sha")==pins["agents"]["01"]["sha"], "workspace approval mismatch"

env=dict(os.environ,CARGO_TARGET_DIR=str(target),RUSTUP_TOOLCHAIN="1.85.1",CARGO_TERM_COLOR="never")
def cargo(*args):return ["cargo","+1.85.1",*args]
gate("toolchain",["rustc","+1.85.1","-Vv"])
gate("core-locked",cargo("build","--locked","--workspace"),src,env=env)
# Prior exact-source tests remain real verified evidence, no redundant generation.
for name in ("core-tests","core-fmt","core-clippy","nature-tests","nature-lib"):
    assert previous[name]["status"]=="pass"
    state[name]=dict(previous[name],mode="verified-upstream-artifact",source_run=46765808070,source_artifact=15549667377)
save()
# Audit the exact immutable 80-row A00 inventory without replacing it with a glob.
reviewed=evidence/"reviewed-source-list.txt"
rows=list(csv.DictReader(inventory.decode("ascii").splitlines(),delimiter="\t"))
assert len(rows)==review["source_policy"]["inventory_count"]
paths=[row["path"] for row in rows]
assert paths==sorted(set(paths))
mismatches=[]
for row in rows:
    path=row["path"];sha=row["origin_commit"];agent=row["owner"]
    rel=Path(path)
    assert not rel.is_absolute() and ".." not in rel.parts
    assert sha==pins["agents"][agent]["sha"]
    assert any(path==p or path.startswith(p+"/") for p in review["owner_paths"][agent])
    file=src/rel
    blob=git("rev-parse",sha+":"+path).decode().strip()
    if not file.is_file() or blob!=row["git_blob_sha1"] or hashlib.sha256(file.read_bytes()).hexdigest()!=row["sha256"] or git("cat-file","blob",blob)!=file.read_bytes():
        mismatches.append(row)
# A00 declares two disjoint reviewed lists, not an automatically generated semantic closure.
semantic_paths=paths
gate_paths=[]
if not pins.get("review_only",True):
    for key in ("semantic_list","gate_inventory"):
        assert re.fullmatch(r"[A-Za-z0-9_.-]+",policy[key])
    sem=git("show",pins["review_ref"]+":docs/coordination/"+policy["semantic_list"])
    gates=git("show",pins["review_ref"]+":docs/coordination/"+policy["gate_inventory"])
    assert hashlib.sha256(sem).hexdigest()==policy["semantic_list_sha256"]
    assert hashlib.sha256(gates).hexdigest()==policy["gate_inventory_sha256"]
    semantic_paths=sem.decode("ascii").splitlines()
    gate_rows=list(csv.DictReader(gates.decode("ascii").splitlines(),delimiter="\t"))
    gate_paths=[r["path"] for r in gate_rows]
    by_path={r["path"]:r for r in rows}
    assert len(gate_rows)==policy["gate_inventory_count"] and all(by_path.get(r["path"])==r for r in gate_rows)
    assert semantic_paths==sorted(set(semantic_paths)) and gate_paths==sorted(set(gate_paths))
    assert not (set(semantic_paths)&set(gate_paths))
    assert set(semantic_paths)|set(gate_paths)==set(paths)
    (evidence/"gate-inventory.tsv").write_bytes(gates)
    assert (src/"Cargo.lock").is_file() and hashlib.sha256((src/"Cargo.lock").read_bytes()).hexdigest()==policy["root_lock_sha256"]
reviewed.write_text("".join(p+"\n" for p in semantic_paths))
(evidence/"source-review-mismatches.json").write_text(json.dumps(mismatches,indent=2))
state["source-inventory"]={"status":"fail" if mismatches else "pass","rows":len(rows),"mismatches":len(mismatches),"sha256":hashlib.sha256(inventory).hexdigest()}
# Present audited bytes do not equal complete approved closure. Require explicit successor review.
approved=(not pins.get("review_only",True)
    and review["source_policy"].get("approval_status")=="approved"
    and review["source_policy"].get("approved_inventory_sha256")==hashlib.sha256(inventory).hexdigest()
    and review["source_policy"].get("approved_candidate")==pins["candidate"]
    and review.get("candidate")==pins["candidate"]
    and policy.get("approved_semantic_list_sha256")==policy.get("semantic_list_sha256")
    and policy.get("approved_gate_inventory_sha256")==policy.get("gate_inventory_sha256")
    and not mismatches)
state["source-review"]={"status":"pass" if approved else "blocked","reason":"explicit reviewed source approval required; 003 is review only"}
missing=[]
for role in review["source_policy"]["required_roles"]:
    prefix="crates/strata-"+role+"/"
    if not (src/(prefix+"Cargo.toml")).is_file() or not any(p.startswith(prefix+"src/") and p.endswith(".rs") for p in paths):missing.append(role)
state["source-closure"]={"status":"fail" if missing else "pass","missing_roles":missing}
save()
gate("cargo-metadata",cargo("metadata","--locked","--format-version","1"),src,stdout=evidence/"cargo-metadata.json",env=env)
if state["cargo-metadata"]["status"]=="pass":
    m=json.loads((evidence/"cargo-metadata.json").read_text())
    ids=set(m["workspace_members"]);members=sorted(p["name"] for p in m["packages"] if p["id"] in ids)
    required=["strata-"+role for role in ("core","math","world","web",*review["source_policy"]["required_roles"])]
    missing_members=sorted(set(required)-set(members))
    assert m["resolve"] is not None
    if not pins.get("review_only",True) and set(members)!=set(required):missing_members.append("unexpected workspace members")
    state["workspace-members"]={"status":"fail" if missing_members else "pass","members":members,"missing":missing_members}
else:state["workspace-members"]={"status":"blocked","requires":["cargo-metadata"]}
save()
# Local disposable commit records exactly the assembled bytes; never pushed.
subprocess.run(["git","init","-q",str(src)],check=True)
subprocess.run(["git","-C",str(src),"add","-f","--all"],check=True)
subprocess.run(["git","-C",str(src),"-c","user.name=A11 QA","-c","user.email=qa@invalid","-c","commit.gpgsign=false","-c","core.hooksPath=/dev/null","commit","-qm","Immutable staged source snapshot"],check=True,env=dict(os.environ,GIT_AUTHOR_DATE="2026-12-01T00:00:00Z",GIT_COMMITTER_DATE="2026-12-01T00:00:00Z"))
assembled=subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
(evidence/"assembled-local-sha.txt").write_text(assembled+"\n")
assert assembled==FROZEN_HEAD, "reassembled commit differs from frozen genesis"
if not pins.get("review_only",True):
    reviewer=src/"experiments/agent-00/review_s1.py"
    assert reviewer.relative_to(src).as_posix() in gate_paths
    args=[sys.executable,str(reviewer),str(src),str(repo),str(evidence/"A00-S1-FREEZE-PINS.json"),str(evidence/"S1-FREEZE-SOURCES.tsv"),str(reviewed),assembled,"--gate-inventory",str(evidence/"gate-inventory.tsv"),"--require-approved"]
    for path in policy.get("reviewed_harnesses",["experiments/agent-02/Cargo.toml","experiments/agent-03/Cargo.toml","experiments/agent-05/s1/Cargo.toml","experiments/agent-06/Cargo.toml","experiments/agent-07/Cargo.toml"]):
        assert path in paths
        args+=["--harness",path]
    gate("independent-source-review",args,requires=("source-review","workspace-members"),stdout=evidence/"a00-review.json",env=env)
else:gate("independent-source-review",requires=("source-review",))
genesis=evidence/"genesis"
generator=genesis/"generator.txt";params=genesis/"params.txt";manifest=genesis/"manifest.bin"
def rust(source,output,libs,extra=()):
    return ["rustc","+1.85.1","--edition=2021","-L","dependency="+str(target/"debug/deps"),*[f"--extern={lib}={target}/debug/lib{lib}.rlib" for lib in libs],*extra,str(source),"-o",str(output)]
gate("manifest-build",cargo("build","--locked","-p","strata-world","--bin","s1_manifest"),src,requires=("core-locked",),env=env)
gate("source-clean-before-genesis",["git","-C",str(src),"diff","--exit-code"],requires=("manifest-build",))
# A01's sole builder already ran. Do not generate another genesis.
gate("manifest", [str(target/"debug/s1_manifest"),"verify",str(src),str(reviewed),str(genesis)],requires=("manifest-build","source-inventory","source-review","source-closure","workspace-members","independent-source-review","source-clean-before-genesis","core-tests","core-fmt","core-clippy","frozen-inputs"))
state["manifest-cli"]={"status":state["manifest"]["status"],"mode":"reused-previous-build; current verify required","source_run":46757458056,"source_artifact":15547355137}
save()
# Carry prior producer gates, including the actual strict history and route failures.
for name,value in previous.items():
    if name not in state:
        state[name]=dict(value,mode="verified-upstream-artifact",source_run=46765808070,source_artifact=15549667377)
save()
records=evidence/"history"
building=evidence/"building"
gate("records-probe-build",rust(qa/"s1_records.rs",work/"records-probe",["strata_core","strata_world"]),requires=("core-locked","independent-source-review"))
gate("building-canonical",[str(work/"records-probe"),"building",str(manifest),str(records),str(building)],requires=("manifest","records-probe-build","parcel-receipt-parity","engineered-byte-parity","history-data"),stdout=evidence/"building-hash.tsv")
if state["building-canonical"]["status"]=="pass":
    lines=(evidence/"building-hash.tsv").read_text().splitlines()
    assert len(lines)==2 and lines[0]=="building\t5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1"
    assert re.fullmatch(r"visual_seed\t[0-9]+",lines[1])
    state["building-canonical"]["scope"]="canonical geometry data only; physical route remains failed"
    save()
# Actual producer scene, no new geometry, no fake GPU readback, no traversal.
a07=src/"experiments/agent-07"
gate("scene-probe-library",cargo("build","--locked","--lib","--manifest-path",str(a07/"Cargo.toml")),src,requires=("building-canonical",),env=env)
gate("scene-probe-source",[sys.executable,str(qa/"scene_bounds_probe_004.py"),str(building/"physics-scene.json"),str(building/"renderer-sources-native.json"),str(evidence/"scene-probe.rs")],requires=("building-canonical",))
gate("scene-probe-build",rust(evidence/"scene-probe.rs",work/"scene-probe",["strata_a07_controller"],("-C","opt-level=2")),requires=("scene-probe-library","scene-probe-source"))
gate("scene-bounds-diagnostic",[str(work/"scene-probe")],requires=("scene-probe-build",),stdout=evidence/"scene-bounds-diagnostic.txt")
if state["scene-bounds-diagnostic"]["status"]=="pass":
    state["scene-bounds-diagnostic"]["scope"]="failure reproduction and local spawn isolation only, no successful route"
gate("source-clean-after-resume",["git","-C",str(src),"diff","--exit-code"])
for folder in ("genesis","natural","history","terrain","building","engineering-execution"):
    assert tree_bytes(evidence/folder)==tree_bytes(upstream/folder),folder
# No physics route => no interior material views, integrated renderer or notebook claims.
state["materials"]={"status":"blocked","requires":["building-route","building-canonical"],"reason":"actual A05/A07 continuous trace required by existing producer route-dir contract"}
state["scope"]={"status":"blocked","offline_accepted":False,"connected_accepted":False,"reason":"strict history and actual building-route still FAIL; independent canonical geometry diagnostic is not S1 acceptance"}
save()
print(json.dumps(state,indent=2))
sys.exit(1)
