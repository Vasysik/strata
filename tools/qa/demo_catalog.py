"""Create local Pages-ready catalog of staged diagnostic candidates, never deploy."""
import hashlib,html,json,re,shutil,sys
from pathlib import Path
root=Path(sys.argv[1]);out=Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
items=[]
for p in sorted(root.glob("a*/candidate/provenance.json")):
    data=json.loads(p.read_text())
    agent=p.parent.parent.name.split("-")[0]
    assert re.fullmatch("a[0-9]{2}",agent)
    hashes=data["sha256"]
    assert "index.html" in hashes
    assert all(re.fullmatch(r"[a-zA-Z0-9_.-]+",name) and name not in (".","..") for name in hashes)
    dest=out/"experiments"/agent
    dest.mkdir(parents=True,exist_ok=False)
    for name,digest in hashes.items():
        f=p.parent/name
        assert f.is_file() and not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest()==digest
        shutil.copyfile(f,dest/name)
    shutil.copyfile(p,dest/"provenance.json")
    items.append({"agent":agent,"source":data["source"],"sha256":hashes,"status":"candidate only","path":"experiments/"+agent+"/"})
(out/"catalog.json").write_text(json.dumps(items,indent=2))
(out/"index.html").write_text("<!doctype html><meta charset=utf-8><title>STRATA QA catalog</title><h1>Verified diagnostic candidates (not public or S1)</h1><p>Owner review and merged-source approval required.</p><ul>"+"".join('<li><a href="'+html.escape(x["path"],quote=True)+'">'+html.escape(x["agent"])+'</a> '+html.escape(x["source"])+'</li>' for x in items)+"</ul>")
