"""Build a downloadable catalog from successful staged candidates, not a deployment."""
import html,json,sys
from pathlib import Path
root=Path(sys.argv[1]);out=Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
items=[]
for p in sorted(root.glob("a*/candidate/provenance.json")):
    data=json.loads(p.read_text())
    if not (p.parent/"index.html").is_file(): continue
    agent=p.parent.parent.name.split("-")[0]
    items.append({"agent":agent,"source":data["source"],"sha256":data.get("sha256",{}),"status":"candidate only"})
(out/"catalog.json").write_text(json.dumps(items,indent=2))
(out/"index.html").write_text("<!doctype html><meta charset=utf-8><title>STRATA QA catalog</title><h1>Verified diagnostic candidates (not public or S1)</h1><p>Owner review and merged-source approval required.</p><ul>"+"".join("<li>"+html.escape(x["agent"]+" "+x["source"])+"</li>" for x in items)+"</ul>")
