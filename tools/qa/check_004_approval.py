"""Fail closed before executing approved 004. Never read old candidate pins."""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

path, report = map(Path, sys.argv[1:])
def need(ok, reason):
    if not ok:
        raise ValueError(reason)
def sha(data):
    return hashlib.sha256(data).hexdigest()

result = {"status": "blocked", "candidate": "s1-stabilization-004"}
try:
    need(path.is_file(), "A00 explicit approval has not been supplied; no historical candidate executed")
    pins=json.loads(path.read_text())
    need(pins["candidate"]=="s1-stabilization-004" and pins["review_only"] is False, "not approved 004")
    ref=pins["review_ref"]
    need(re.fullmatch("[0-9a-f]{40}",ref), "review commit not immutable")
    result["review_ref"]=ref
    with tempfile.TemporaryDirectory() as tmp:
        def git(*args):
            return subprocess.check_output(["git","-C",tmp,*args])
        git("init","-q")
        git("remote","add","origin","https://github.com/Vasysik/strata.git")
        git("fetch","--no-tags","--depth=1","origin",ref)
        need(git("rev-parse","FETCH_HEAD").decode().strip()==ref,"review identity mismatch")
        need(pins["review_pins"]=="S1-004-PINS.json","wrong review document")
        raw=git("show",ref+":docs/coordination/S1-004-PINS.json")
        review=json.loads(raw)
        local={k:v for k,v in pins.items() if k not in ("review_ref","review_pins")}
        need(local==review,"local pin file differs from A00 approved metadata")
        policy=review["source_policy"]
        need(policy["approval_status"]=="approved","A00 approval pending")
        need(policy["approved_candidate"]==review["candidate"],"approved candidate mismatch")
        need(policy["approved_workspace_sha"]==review["agents"]["01"]["sha"]=="f6e3785e0c19d67ff539d3f21e2144ff99407418","approved workspace mismatch")
        need(review["agents"]["11"]["sha"]=="63a61f61f80613c1e4c11205396d30f8efa097d7","review must include corrected QA")
        for file_key,digest_key in (("inventory","inventory_sha256"),("semantic_list","semantic_list_sha256"),("gate_inventory","gate_inventory_sha256")):
            name=policy[file_key]
            need(re.fullmatch("[A-Za-z0-9_.-]+",name),"unsafe review file")
            actual=sha(git("show",ref+":docs/coordination/"+name))
            need(actual==policy[digest_key]==policy["approved_"+digest_key],"approval digest mismatch: "+file_key)
            result[digest_key]=actual
        need(policy["semantic_list_sha256"]=="c04f2fbfd95a842c993556778f99c79b25c6639309f71ac0921392e034e5ee8e","semantic closure changed")
        need(policy["root_lock_sha256"]=="24580e0f43f039ba10cd194e3dc51977fd8848ad919b9cab0abbdc40d18cfeef","root lock mismatch")
        need(review["visual_review"]["exposure"]==850 and review["visual_review"]["approved"] is True,"visual review settings mismatch")
        need(review["network"]["enabled"] is False,"network must remain disabled")
        need(review["external_gate_artifacts"]["legacy"]["run_artifact"]==15535019624 and review["external_gate_artifacts"]["storage"]["run_artifact"]==15542580370,"external artifacts mismatch")
    result.update(status="pass",approved_workspace_sha=policy["approved_workspace_sha"],review_sha256=sha(raw))
except Exception as error:
    result["reason"]=str(error)
    raise
finally:
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(result,indent=2)+"\n")
