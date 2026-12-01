"""Stage a candidate ONLY from a successful same-run experiment; never deploy.
The caller must check the job status. Owner reviews and promotes merged source separately.
"""
import json
import shutil
import sys
from pathlib import Path

def main():
    agent, subject, evidence, output = sys.argv[1:]
    subject,evidence,output=map(Path,(subject,evidence,output))
    rows=(evidence/"status.tsv").read_text().splitlines()[1:]
    assert rows and all(row.split("\t")[-1]=="0" for row in rows), "failed checks"
    assert agent=="10", "only A10 browser candidate enabled initially"
    src=subject/"experiments/agent-10"
    output.mkdir(parents=True,exist_ok=False)
    for name in ("index.html","app.mjs","model.mjs","audio.mjs"):
        p=src/name
        assert p.is_file() and not p.is_symlink()
        shutil.copyfile(p,output/name)
    for engine in ("chromium","firefox"):
        p=evidence/("browser-"+engine)/"exploration.png"
        assert p.is_file() and not p.is_symlink()
        shutil.copyfile(p,output/(engine+".png"))
    (output/"provenance.json").write_text(json.dumps({"source":(evidence/"source.txt").read_text(),"publication":"candidate only; requires owner approval and merge"},indent=2))
if __name__=="__main__": main()
