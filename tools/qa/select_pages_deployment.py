"""Pin the exact latest successful owner-main deploy using Actions API, never live build.json."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
REPO="Vasysik/strata"
def api(endpoint,*fields):
    cmd=["gh","api","--method","GET",endpoint]
    for field in fields:cmd+=["-f",field]
    return json.loads(subprocess.check_output(cmd))
def choose(runs, fetch_jobs):
    # No fallback to a previous run if the latest successful workflow did not deploy.
    assert runs
    run=max(runs,key=lambda r:r["run_number"])
    assert run["head_branch"]=="main" and run["event"]=="push" and run["conclusion"]=="success"
    assert run["head_repository"]["full_name"].lower()==REPO.lower()
    assert re.fullmatch(r"[a-f0-9]{40}",run["head_sha"])
    jobs=fetch_jobs(run["id"])
    byname={j["name"]:j for j in jobs}
    assert set(byname)=={"build","smoke","deploy"},byname.keys()
    assert all(j["conclusion"]=="success" and j["status"]=="completed" for j in jobs)
    assert all(j["head_sha"]==run["head_sha"] for j in jobs)
    assert all(j["run_id"]==run["id"] for j in jobs)
    return {"run_id":run["id"],"sha":run["head_sha"],"run_number":run["run_number"],"jobs":{k:{"id":j["id"],"conclusion":j["conclusion"],"completed_at":j["completed_at"]} for k,j in byname.items()},"selection":"latest successful main push workflow with completed build, smoke, and deploy; no live metadata used as expectation"}
def main():
    report=Path(sys.argv[1])
    report.parent.mkdir(parents=True,exist_ok=True)
    runs=api(f"repos/{REPO}/actions/workflows/pages-preview.yml/runs","branch=main","event=push","status=success","per_page=20")["workflow_runs"]
    receipt=choose(runs,lambda run:api(f"repos/{REPO}/actions/runs/{run}/jobs","per_page=100")["jobs"])
    report.write_text(json.dumps(receipt,indent=2)+"\n")
    with open(os.environ["GITHUB_OUTPUT"],"a") as out:
        out.write("sha="+receipt["sha"]+"\n")
    print(json.dumps(receipt,indent=2))
if __name__=="__main__":main()
