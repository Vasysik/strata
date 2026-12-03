"""Stage a candidate ONLY from a successful same-run experiment; never deploy.
The caller must check the job status. Owner reviews and promotes merged source separately.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

def main():
    agent, subject, evidence, output = sys.argv[1:]
    subject,evidence,output=map(Path,(subject,evidence,output))
    rows=(evidence/"status.tsv").read_text().splitlines()[1:]
    assert rows and all(row.split("\t")[-1]=="0" for row in rows), "failed checks"
    src=subject/("experiments/agent-"+agent)
    if agent=="01":
        pairs=[(evidence/"c1"/name,name) for name in ("index.html","c1.mjs","strata_web.wasm","vectors.txt","native-vectors.txt","SHA256SUMS")]
        pairs += [(evidence/("c1-"+engine+".png"),engine+".png") for engine in ("chromium","firefox")]
    elif agent=="02":
        pairs=[(evidence/"preview-prefix/experiments/a02"/name,name) for name in ("index.html","renderer.js","records.mjs","demo.mjs","strata_a02.wasm","build.json")]
        pairs.append((evidence/"renderer-packaged/webgl2.png","chromium.png"))
    elif agent=="04":
        pairs=[(evidence/"atlas.html","index.html"),(evidence/"graph.json","graph.json"),(evidence/"browser-chromium"/"screen.png","chromium.png")]
    elif agent=="06":
        pairs=[(evidence/"atlas"/"preview.html","index.html"),(evidence/"atlas"/"albedo.rgba","albedo.rgba"),(evidence/"atlas"/"roughness.r8","roughness.r8"),(evidence/"browser-chromium"/"screen.png","chromium.png")]
    elif agent=="07":
        pairs=[(evidence/"physics-site"/name,name) for name in ("index.html","physics.js","strata_a07_controller.wasm")]
        pairs.append((evidence/"physics.png","chromium.png"))
    elif agent=="10":
        pairs=[(src/name,name) for name in ("index.html","app.mjs","model.mjs","audio.mjs")]
        pairs += [(evidence/("browser-"+engine)/"exploration.png",engine+".png") for engine in ("chromium","firefox")]
    else:
        raise ValueError("not a static browser candidate")
    output.mkdir(parents=True,exist_ok=False)
    hashes={}
    for p,name in pairs:
        assert p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=32*1024*1024,p
        shutil.copyfile(p,output/name)
        hashes[name]=hashlib.sha256((output/name).read_bytes()).hexdigest()
    (output/"provenance.json").write_text(json.dumps({"source":(evidence/"source.txt").read_text(),"scope":"isolated diagnostic/legacy; not S1 acceptance","publication":"candidate only; requires owner approval and merge","sha256":hashes},indent=2))
if __name__=="__main__": main()
