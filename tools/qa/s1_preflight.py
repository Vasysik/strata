"""Exact A00 004 preflight. No genesis, no approval, no lock regeneration."""
import csv, hashlib, json, os, re, subprocess, sys
from pathlib import Path
ref, work, evidence = sys.argv[1:]
assert re.fullmatch("[0-9a-f]{40}", ref)
work, evidence = Path(work).resolve(), Path(evidence).resolve()
work.mkdir(); evidence.mkdir(exist_ok=True)
objects=work/"objects"; src=work/"source"; src.mkdir()
def run(*a, cwd=objects):
    return subprocess.check_output(a,cwd=cwd)
objects.mkdir()
run("git","init","-q")
run("git","remote","add","origin","https://github.com/Vasysik/strata.git")
def fetch(sha):
    assert re.fullmatch("[0-9a-f]{40}",sha)
    run("git","fetch","--no-tags","--depth=1","origin",sha)
    assert run("git","rev-parse","FETCH_HEAD").decode().strip()==sha
fetch(ref)
def review_file(name):
    assert re.fullmatch("[A-Za-z0-9_.-]+",name)
    data=run("git","show",ref+":docs/coordination/"+name)
    (evidence/name).write_bytes(data)
    return data
pins=json.loads(review_file("S1-004-PINS.json")); policy=pins["source_policy"]
assert pins["candidate"]=="s1-stabilization-004"
assert pins["toolchain"]=="1.85.1"
assert pins["network"]["enabled"] is False
assert policy["approval_status"]=="pending_preflight"
raw=review_file(policy["inventory"])
review_file(policy["semantic_list"]);review_file(policy["gate_inventory"])
assert hashlib.sha256(raw).hexdigest()==policy["inventory_sha256"]
rows=list(csv.DictReader(raw.decode("ascii").splitlines(),delimiter="\t"))
assert len(rows)==policy["inventory_count"]
for owner, entry in sorted(pins["agents"].items()):
    sha=entry["sha"]; fetch(sha)
    for row in rows:
        if row["owner"]!=owner:continue
        name=row["path"]; rel=Path(name)
        assert not rel.is_absolute() and ".." not in rel.parts
        assert sha==row["origin_commit"]
        assert any(name==p or name.startswith(p+"/") for p in pins["owner_paths"][owner])
        line=run("git","ls-tree",sha,"--",name).decode().strip()
        meta,path=line.split("\t"); mode,kind,blob=meta.split()
        assert path==name and kind=="blob" and mode in ("100644","100755") and blob==row["git_blob_sha1"]
        data=run("git","cat-file","blob",blob)
        assert hashlib.sha256(data).hexdigest()==row["sha256"]
        f=src/rel;assert not f.exists();f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(data);f.chmod(0o755 if mode=="100755" else 0o644)
run("git","init","-q",cwd=src)
run("git","add","-f","--all",cwd=src)
run("git","-c","user.name=A11 QA","-c","user.email=qa@invalid","-c","commit.gpgsign=false","commit","-qm","Exact A00 004 preflight",cwd=src)
head=run("git","rev-parse","HEAD",cwd=src).decode().strip()
(evidence/"assembled-head.txt").write_text(head+"\n")
(evidence/"review-ref.txt").write_text(ref+"\n")
assert set(run("git","ls-files","-z",cwd=src).decode().strip("\0").split("\0"))=={r["path"] for r in rows}
args=[sys.executable,str(src/"experiments/agent-00/review_s1.py"),str(src),str(objects),str(evidence/"S1-004-PINS.json"),str(evidence/policy["inventory"]),str(evidence/policy["semantic_list"]),head,"--gate-inventory",str(evidence/policy["gate_inventory"])]
for path in policy["reviewed_harnesses"]:args+=["--harness",path]
with (evidence/"preflight.json").open("w") as out:
    subprocess.run(args,cwd=src,check=True,stdout=out)
run("git","diff","--exit-code",cwd=src)
assert not (src/"manifest.bin").exists()
print("004 exact source/metadata preflight PASS. Approval and genesis remain separate.")
