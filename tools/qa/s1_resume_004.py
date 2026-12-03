"""004 resume from frozen official bytes; only history and material-query-build disable release LTO. Derived from reviewed 63a61f6 s1_staged.py; original remains intact."""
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

pins_file, work, evidence, frozen, previous_resume=map(lambda p:Path(p).resolve(),sys.argv[1:])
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
assert digest(frozen/"hashes.json")=="81888a25138a3c959f1e42785ee671b151aee88d5121e4b8a3f040acca9a2938"
hashes=json.loads((frozen/"hashes.json").read_text())
actual=tree_bytes(frozen)
assert set(actual)==set(hashes)|{"hashes.json"}
mismatches=sorted(k for k,v in hashes.items() if actual[k]!=v)
assert mismatches==["pipeline.log"],mismatches
assert (frozen/"pins.json").read_bytes()==pins_file.read_bytes()
previous=json.loads((frozen/"gates.json").read_text())
assert previous["manifest-cli"]["status"]==previous["manifest"]["status"]==previous["natural-seam"]["status"]=="pass"
assert previous["history"]["status"]==previous["material-query-build"]["status"]=="fail"
assert (frozen/"genesis/world-id.txt").read_text().strip()==FROZEN_WORLD
assert json.loads((frozen/"genesis/build.json").read_text())["commit"]==FROZEN_HEAD
assert digest(frozen/"genesis/manifest.bin")==digest(frozen/"natural/manifest.bin")=="78d623e423a654c8272bac3db6e1d980c5a1c2331815655185954d516a10f08d"
for line in (frozen/"genesis/SHA256SUMS").read_text().splitlines():
    h,name=line.split("  ")
    assert name in {"build.json","generator.txt","manifest.bin","params.txt","world-id.txt"} and digest(frozen/"genesis"/name)==h
assert len((frozen/"genesis/SHA256SUMS").read_text().splitlines())==5
assert len(tree_bytes(frozen/"genesis"))==6 and len(tree_bytes(frozen/"natural"))==12
for folder in ("genesis","natural"):shutil.copytree(frozen/folder,evidence/folder)
(evidence/"frozen-inputs.json").write_text(json.dumps({"run":46757458056,"artifact":15547355137,"reported_zip_sha256":"34c7bba68be0ccfedfe3e68196e56cb248d4782aff2a9709a28eacfa496ce1c6","source_hashes_sha256":digest(frozen/"hashes.json"),"original_known_mismatch":mismatches,"world_id":FROZEN_WORLD,"assembled_head":FROZEN_HEAD,"frozen_files":{k:v for k,v in hashes.items() if k.startswith(("genesis/","natural/"))}},indent=2))
assert digest(previous_resume/"hashes.json")=="21071ea3d0cb370074c2a480813c171593433887c388d241ae883e1f53bd0846"
prev_hashes=json.loads((previous_resume/"hashes.json").read_text())
prev_actual=tree_bytes(previous_resume)
assert len(prev_hashes)==94 and set(prev_actual)==set(prev_hashes)|{"hashes.json"}
assert all(prev_actual[k]==v for k,v in prev_hashes.items())
assert tree_bytes(previous_resume/"genesis")==tree_bytes(frozen/"genesis")
assert tree_bytes(previous_resume/"natural")==tree_bytes(frozen/"natural")
assert (previous_resume/"history/diagnostics/first.log").read_bytes()==(previous_resume/"history/diagnostics/second.log").read_bytes()
(evidence/"previous-resume.json").write_text(json.dumps({"run":46760292579,"artifact":15546472986,"hashes_sha256":digest(previous_resume/"hashes.json"),"verified_files":94,"history_first_log":prev_hashes["history/diagnostics/first.log"],"history_first_report":prev_hashes["history/diagnostics/first.json"],"strict_failure":"adapter-fmt"},indent=2))
state["frozen-inputs"]={"status":"pass","world_id":FROZEN_WORLD,"files":18}
def save():
    (evidence/"gates.json").write_text(json.dumps(state,indent=2))
def gate(name,cmd=None,cwd=None,requires=(),stdout=None,env=None):
    if any(state.get(x,{}).get("status")!="pass" for x in requires):
        state[name]={"status":"blocked","requires":list(requires)};save();return False
    if cmd is None:
        state[name]={"status":"blocked","reason":"producer does not yet expose the required same-world artifact/API"};save();return False
    if env is not None:
        assert "CARGO_PROFILE_RELEASE_LTO" not in env
    if name in ("history","material-query-build"):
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
    (evidence/"resume-gate.diff").write_text("".join(difflib.unified_diff(old.splitlines(keepends=True),new.splitlines(keepends=True),fromfile="reviewed-s1_staged.py",tofile="s1_resume_004.py")))
    (evidence/"resume-executor.json").write_text(json.dumps({"reviewed_qa_sha":pins["agents"]["11"]["sha"],"reviewed_script_sha256":digest(qa/"s1_staged.py"),"resume_script_sha256":digest(Path(__file__)),"workflow_sha":os.environ.get("GITHUB_WORKFLOW_SHA"),"scope":["history","material-query-build"]},indent=2))
    # The reviewed workspace is authoritative; legacy prototype is not a semantic input.
    assert policy.get("approved_workspace_sha")==pins["agents"]["01"]["sha"], "workspace approval mismatch"

env=dict(os.environ,CARGO_TARGET_DIR=str(target),RUSTUP_TOOLCHAIN="1.85.1",CARGO_TERM_COLOR="never")
def cargo(*args):return ["cargo","+1.85.1",*args]
gate("toolchain",["rustc","+1.85.1","-Vv"])
gate("core-locked",cargo("build","--locked","--workspace"),src,env=env)
gate("core-tests",cargo("test","--locked","--workspace"),src,requires=("core-locked",),env=env)
gate("core-fmt",cargo("fmt","--all","--","--check"),src,env=env)
gate("core-clippy",cargo("clippy","--locked","--workspace","--all-targets","--","-D","warnings"),src,env=env)
gate("nature-tests",cargo("test","--locked","--manifest-path","experiments/agent-03/Cargo.toml"),src,env=env)
gate("nature-lib",cargo("build","--locked","--lib","--manifest-path","experiments/agent-03/Cargo.toml"),src,env=env)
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
assert tree_bytes(evidence/"natural")==tree_bytes(frozen/"natural")
state["natural-seam"]={"status":"pass" if state["manifest"]["status"]=="pass" else "blocked","mode":"verified-frozen-artifact","source_run":46757458056,"source_artifact":15547355137}
save()
# A04 needs A01 membership and committed lock. Check actual package independently.
gate("terrain-crate",cargo("test","--locked","-p","strata-terrain"),src,requires=("core-locked",),env=env)
gate("history-crate",cargo("test","--locked","-p","strata-history"),src,requires=("core-locked",),env=env)
records=evidence/"history"
gate("history",[sys.executable,str(qa/"history_capture_004.py"),str(records),str(genesis),str(src),str(reviewed)],src,requires=("manifest","natural-seam","history-crate"),env=env)
graph=records/"history.json"
reproduced=records/"diagnostics/nature"
if reproduced.is_dir():
    expected=tree_bytes(frozen/"natural")
    observed=tree_bytes(reproduced)
    # diagnose.py intentionally adds one noncanonical report to A03 outputs.
    extras=sorted(set(observed)-set(expected))
    differing=sorted(k for k in expected if expected[k]!=observed.get(k))
    assert extras==["diagnostics.json"],extras
    assert json.loads((reproduced/"diagnostics.json").read_text())["world"]==FROZEN_WORLD
    assert observed["diagnostics.json"]==prev_hashes["history/diagnostics/nature/diagnostics.json"]
    (evidence/"history-nature-parity.json").write_text(json.dumps({"expected":expected,"observed":observed,"differing":differing,"diagnostic_only_extras":extras},indent=2))
    state["history-nature-parity"]={"status":"fail" if differing else "pass","files":len(expected),"mismatches":len(differing)}
else:state["history-nature-parity"]={"status":"blocked","requires":["history"]}
save()
# A04 strict gate remains red if rustfmt or any other check fails. A separate
# diagnostic-only actual-data gate can consume the pre-lint captured producer
# output, only after repeats, actual test, exact selection and original-world parity.
if (records/"diagnostics/capture-complete.txt").is_file():
    try:
        for name in ("first.log","first.json","second.log","second.json"):
            assert digest(records/"diagnostics"/name)==prev_hashes["history/diagnostics/"+name]
        assert (records/"manifest.bin").read_bytes()==manifest.read_bytes()
        index=json.loads((records/"records.json").read_text())
        assert index["world"]==FROZEN_WORLD
        assert index["selected_parcel"]=="4c05bcfe25fc2d96d9c7df8951ca3a93cdcf20c0ff5d036ebb276358325c54c7"
        assert index["selected_history"]=="477845d885000e678fc84d18a1f5457571d64c30131e6b3bbfef203b59ec12c2"
        strict=dict(line.split("\t") for line in (records/"diagnostics/strict-status.tsv").read_text().splitlines())
        assert set(strict)=={"history-fmt","history-clippy","adapter-fmt","adapter-clippy","browser"}
        # No lint waiver: diagnostic artifacts only, never full offline acceptance.
        state["history-data"]={"status":"pass","scope":"diagnostic actual output; strict history gate remains separate","strict":strict,"parcel":index["selected_parcel"],"history":index["selected_history"]}
    except Exception as e:
        state["history-data"]={"status":"fail","error":str(e)}
else:state["history-data"]={"status":"blocked","reason":"producer data capture not reached"}
save()
gate("history-browser",[sys.executable,str(a04/"s1/browser_smoke.py"),str(records)],requires=("history-data","history-nature-parity"))
gate("records-probe-build",rust(qa/"s1_records.rs",work/"records-probe",["strata_core","strata_world"]),requires=("core-locked",))
gate("parcel",[str(work/"records-probe"),"history",str(manifest),str(records)],requires=("history-data","history-nature-parity","records-probe-build"),stdout=evidence/"record-hashes.tsv")
# A03's check.sh currently insists on an exact A01 checkout, not a local assembly.
# Preserve that check. No rewrites of the producer script or its expected SHA.
a01_checkout=work/"a01-checkout"
if not pins.get("review_only",True):fetch(pins["a03_foundation_ref"])
gate("a01-checkout",["git","-C",str(repo),"worktree","add","--detach",str(a01_checkout),pins.get("a03_foundation_ref",pins["agents"]["01"]["sha"])])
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
gate("material-query-build",["bash",str(a06/"integration/build-query.sh"),str(src),str(work/"a06-query")],requires=("core-locked","nature-adapter"),env=env)
if state["material-query-build"]["status"]=="pass":
    (evidence/"material-query-executable.sha256").write_text(digest(work/"a06-query/selected-query")+"\n")
    archive=work/"a06-query/target/release/libstrata_world.rlib"
    members=subprocess.check_output(["ar","t",str(archive)],text=True).splitlines()
    objects=[x for x in members if x.endswith(".o")]
    assert objects
    with (evidence/"material-query-rlib-object.txt").open("w") as log:
        log.write(str(archive)+"\n")
        for member in objects:
            raw=subprocess.check_output(["ar","p",str(archive),member])
            log.write(member+" "+raw[:8].hex()+"\n")
    assert all(subprocess.check_output(["ar","p",str(archive),x])[:4]==b"\x7fELF" for x in objects)
gate("material-query",[str(work/"a06-query/selected-query"),str(manifest),str(generator),str(params),str(records/"selected-parcel.bin"),str(evidence/"selected-terrain-query.bin")],requires=("parcel","material-query-build"))
gate("material-query-match",["cmp",str(evidence/"selected-terrain-query.bin"),str(records/"selected-terrain-query.bin")],requires=("material-query","parcel"))
materials=evidence/"materials"
# Resolve graph and tiles from actual producer catalog, not filename assumptions.
if all(state[k]["status"]=="pass" for k in ("parcel","building-canonical","material-bridge","material-query-match")):
    try:
        index=json.loads((records/"records.json").read_text())
        doc=json.loads(graph.read_text())
        selected=next(p for p in doc["epochs"][-1]["parcels"] if p["id"]==index["selected_parcel"])
        selected_event=next(e for e in doc["events"] if e["id"]==index["selected_history"])
        history_record=records/next(x["file"] for x in index["graphs"] if x["region"]==selected_event["region"])
        tile_rows=list(csv.DictReader((building/"terrain-tiles.csv").read_text().splitlines()))
        assert tile_rows and len(tile_rows)==len({(r["chunk_x"],r["chunk_z"]) for r in tile_rows})
        tiles=[]
        for row in tile_rows:
            name=row["record"]
            assert Path(name).name==name and re.fullmatch(r"[a-f0-9]{64}",row["source_hash"])
            tile=building/name
            assert tile.is_file() and not tile.is_symlink()
            tiles.append(tile)
        # 850 is an explicit reviewed visual exposure proxy, never a climate/seed override.
        exposure=review.get("visual_review",{}).get("exposure")
        assert type(exposure) is int and 0<=exposure<=1000, "A00 visual exposure review missing"
        gate("materials",[sys.executable,str(a06/"integration/build_package.py"),str(graph),str(records/"handoff.json"),str(building/"building.c1"),str(records/"selected-terrain-query.bin"),str(records/"selected-parcel.bin"),str(history_record),str(manifest),str(generator),str(params),str(work/"a06-bridge/visual-seed"),str(materials),"--exposure",str(exposure),"--route-dir",str(building),"--tiles",*map(str,tiles)],a06,env=env)
    except Exception as e:
        state["materials"]={"status":"fail","error":str(e)};save()
else:gate("materials",requires=("parcel","building-canonical","material-bridge","material-query-match"))
render=evidence/"renderer"
gate("renderer-wasm",cargo("build","--locked","--release","--target","wasm32-unknown-unknown","--manifest-path",str(a02/"Cargo.toml")),src,env=env)
gate("renderer-package",[sys.executable,str(a02/"stage_s1.py"),str(manifest),str(generator),str(params),str(records/"handoff.json"),str(terrain),str(building),str(materials),str(render),"--wasm",str(target/"wasm32-unknown-unknown/release/strata_a02.wasm")],a02,requires=("materials","engineered-terrain","renderer-wasm"),env=env)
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
gate("continuous-route",["node",str(a07/"web/s1-route.mjs"),str(wasm),str(building/"physics-scene.json"),str(evidence/"renderer-browser/renderer-sources.json"),str(building/"route.json"),str(evidence/"physics-route")],requires=("building-route","physics-wasm","renderer-browser"))
if state["continuous-route"]["status"]=="pass":
    physics_site=work/"physics-site";physics_site.mkdir()
    shutil.copyfile(a07/"web/scene.mjs",physics_site/"scene.mjs")
    shutil.copyfile(wasm,physics_site/wasm.name)
    with (evidence/"physics-http.log").open("w") as log:
        server=subprocess.Popen([sys.executable,"-m","http.server","8087","--bind","127.0.0.1","--directory",str(physics_site)],stdout=log,stderr=log)
        try:
            gate("physics-http",["bash","-c","for i in {1..20}; do curl -fsS http://127.0.0.1:8087/scene.mjs >/dev/null && exit 0; sleep 1; done; exit 1"])
            gate("physics-browser",[sys.executable,str(a07/"web/s1-browser-route.py"),"http://127.0.0.1:8087/",str(building/"physics-scene.json"),str(evidence/"renderer-browser/renderer-sources.json"),str(building/"route.json"),str(evidence/"physics-browser")],requires=("physics-http","renderer-browser"))
        finally:server.terminate();server.wait()
else:gate("physics-browser",requires=("continuous-route",))
gate("route-parity",[sys.executable,str(a07/"web/compare-route.py"),str(building),str(evidence/"physics-browser"),str(evidence/"renderer-browser/renderer-sources.json")],requires=("physics-browser",),stdout=evidence/"route-parity.json")
gate("a10-projector",rust(a10/"s1-project.rs",work/"s1-project",["strata_core","strata_math","strata_world"],("-D","warnings",)),requires=("core-locked",))
producers=evidence/"producers.json"
producers.write_text(json.dumps({"A"+k:v["sha"] for k,v in pins["agents"].items() if "01"<=k<="07"},indent=2))
a10producer=work/"a10-producer";site=evidence/"s1-browser"
if all(state[k]["status"]=="pass" for k in ("renderer-package","materials","parcel","route-parity","a10-projector")):
    gate("a10-prepare",[sys.executable,str(a10/"prepare-s1.py"),str(manifest),str(generator),str(params),str(render),str(building),str(records/"selected-parcel.bin"),str(history_record),str(graph),str(records/"handoff.json"),str(materials),str(work/"s1-project"),str(a07/"web/scene.mjs"),str(wasm),str(producers),str(a10producer)],a10,env=env)
else:gate("a10-prepare",requires=("renderer-package","materials","parcel","continuous-route","a10-projector"))
# A10 requires the two immutable reviewed artifacts, and verifies all copied bytes itself.
external=Path(os.environ.get("S1_EXTERNAL_ARTIFACTS",str(work/"missing-external"))).resolve()
legacy=external/"legacy"/"legacy-site"
storage=external/"storage"/"site"
gate("browser-package",["node",str(a10/"stage-s1.mjs"),str(a10producer),str(site),str(legacy),str(storage)],src,requires=("a10-prepare",))
# A10 requires a measured keyboard/mouse replay for this exact route. A07's
# controller-waypoint CSV is not a browser input sequence; never fabricate it.
route_inputs=building/"route-inputs.json"
for browser in ("chromium","firefox"):
    if state["browser-package"]["status"]=="pass" and not pins.get("review_only",True):
        gate("browser-route-"+browser,[sys.executable,str(a10/"s1-smoke.py"),str(site),"auto",str(evidence/("browser-"+browser)),"--browser",browser],requires=("browser-package","renderer-browser","continuous-route"))
    else:
        gate("browser-route-"+browser,requires=("browser-package",))
        if state["browser-package"]["status"]=="pass":
            state["browser-route-"+browser]["reason"]="003 review-only snapshot; actual A10 auto route reserved for approved successor"
gate("source-clean-after-resume",["git","-C",str(src),"diff","--exit-code"])
assert tree_bytes(evidence/"genesis")==tree_bytes(frozen/"genesis")
assert tree_bytes(evidence/"natural")==tree_bytes(frozen/"natural")
offline=all(g["status"]=="pass" for g in state.values())
state["scope"]={"status":"pass" if offline else "blocked","offline_accepted":offline,"connected_accepted":False,"reason":"connected acceptance separately requires A08/A09"}

save()
# Final hashes are written by the workflow only after the pipeline process and tee exit.
print(json.dumps(state,indent=2))
sys.exit(0 if all(x["status"]=="pass" for x in state.values()) else 1)
