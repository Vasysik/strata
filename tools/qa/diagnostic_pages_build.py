"""Rebuild exact reviewed diagnostic runtime bytes. No expiring artifact dependency."""
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/"diagnostic-pages-pins.json").read_text())
NAMES={"a01":"C1 codec and deterministic vectors","a02":"Renderer fixture","a04":"Six-era historical fixture","a06":"Material atlas","a07":"WASM physics fixture","a10":"Offline notebook fixture"}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(cwd,*args,stdout=None):
    subprocess.run(args,cwd=cwd,check=True,stdout=stdout,env=dict(os.environ,RUSTUP_TOOLCHAIN="1.85.1"))

def root_hashes(site):
    return {p.relative_to(site).as_posix():digest(p) for p in site.rglob("*") if p.is_file() and p.relative_to(site).parts[0]!="experiments"}

def verify(site):
    root=site/"experiments"
    assert root.is_dir()
    meta=json.loads((root/"catalog.json").read_text())
    assert meta["pins"]==PINS
    assert meta["legacy_root_sha256"]==root_hashes(site),"legacy root changed"
    expected={"index.html","catalog.json"}
    for agent,pin in PINS["agents"].items():
        for name,h in pin["files"].items():
            f=root/agent/name
            assert f.is_file() and not f.is_symlink() and digest(f)==h,(agent,name)
            expected.add(agent+"/"+name)
        p=root/agent/"provenance.json"
        assert json.loads(p.read_text())=={"agent":agent,"scope":PINS["scope"],**pin}
        expected.add(agent+"/provenance.json")
    assert {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}==expected
    assert not any(p.is_symlink() for p in site.rglob("*"))

def main(site):
    before=root_hashes(site)
    assert set(before)=={".nojekyll","index.html","standalone.html","game.js","core/strata_core.wasm","build.json"}
    out=site/"experiments"
    out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="strata-demo-build-") as tmp:
        tmp=Path(tmp)
        for agent,pin in PINS["agents"].items():
            sha=pin["sha"]
            assert re.fullmatch("[0-9a-f]{40}",sha)
            src=tmp/agent;src.mkdir()
            run(src,"git","init","-q")
            run(src,"git","remote","add","origin","https://github.com/Vasysik/strata.git")
            run(src,"git","fetch","--no-tags","--depth=1","origin",sha)
            run(src,"git","checkout","--detach","FETCH_HEAD")
            assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=src,text=True).strip()==sha
            dest=out/agent;dest.mkdir()
            e=src/("experiments/agent-"+agent[1:])
            if agent=="a01":
                run(src,"bash","crates/strata-web/build-pages.sh",str(dest))
            elif agent=="a02":
                run(e,"python3","package_pages.py",str(dest))
            elif agent=="a04":
                for mode,name in (("json","graph.json"),("atlas","index.html")):
                    with (dest/name).open("wb") as stream:
                        run(e,"cargo","run","--locked","--",mode,stdout=stream)
            elif agent=="a06":
                atlas=tmp/"atlas"
                run(e,"cargo","run","--locked","--release","--",str(atlas),"42")
                for name in ("albedo.rgba","roughness.r8"):
                    shutil.copyfile(atlas/name,dest/name)
                shutil.copyfile(atlas/"preview.html",dest/"index.html")
            elif agent=="a07":
                run(e,"cargo","build","--locked","--release","--lib","--target","wasm32-unknown-unknown")
                for name in ("index.html","physics.js"):
                    shutil.copyfile(e/"web"/name,dest/name)
                shutil.copyfile(e/"target/wasm32-unknown-unknown/release/strata_a07_controller.wasm",dest/"strata_a07_controller.wasm")
            elif agent=="a10":
                for name in pin["files"]:
                    shutil.copyfile(e/name,dest/name)
            for name,h in pin["files"].items():
                assert re.fullmatch("[A-Za-z0-9_.-]+",name) and name not in (".","..")
                assert digest(dest/name)==h,(agent,name,digest(dest/name),h)
            run(src,"git","diff","--exit-code")
            (dest/"provenance.json").write_text(json.dumps({"agent":agent,"scope":PINS["scope"],**pin},indent=2)+"\n")
    (out/"catalog.json").write_text(json.dumps({"pins":PINS,"legacy_root_sha256":before},indent=2)+"\n")
    links="".join('<li><a href="'+agent+'/">'+html.escape(NAMES[agent])+'</a> <code>'+pin["sha"][:12]+'</code></li>' for agent,pin in PINS["agents"].items())
    (out/"index.html").write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>STRATA diagnostic demos</title><style>body{background:#171919;color:#ddd;font:16px system-ui;max-width:760px;margin:2em auto;padding:1em}a{color:#c5d9d2}li{margin:1em 0}</style><h1>STRATA diagnostic demos</h1><p>Frozen isolated experiments, not the shared S1 world. No network activation.</p><p><a href="../">Return to legacy prototype</a></p><ul>'+links+'</ul><p><a href="catalog.json">Exact source and file hashes</a></p>')
    verify(site)

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--verify":verify(Path(sys.argv[2]).resolve())
    else:main(Path(sys.argv[1]).resolve())
