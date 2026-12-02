"""Stage real supported landing observation, no interior layer without independent contacts."""
import argparse
import json
from pathlib import Path
import shutil
from stage_ensemble_player import build, digest, one

TRACE_SHA="3adbedee414628b5954711665abccaeb25312afa099e8ab90d6c7147ffbe4bf5"
PHYSICS_SHA="cea3e50132b34d8527b22ad3e45a7901b6c130a3030670c2f116e9b303553c81"

def start(a):
    if a.trace.stat().st_size!=1772 or digest(a.trace)!=TRACE_SHA:
        raise ValueError("Require the exact independently supported ground landing source")
    build(a.legacy,a.output,a.terrain,a.index,a.receipt,a.wasm,PHYSICS_SHA)
    root=a.output
    shutil.copyfile(Path(__file__).with_name("successor-landing-trace.mjs"),root/"successor-landing-trace.mjs")
    shutil.copyfile(a.trace,root/"successor-input/landing-key-register.json")
    pins=root/"ensemble-pins.mjs"
    body=json.loads(pins.read_text().removeprefix("export const ensemblePins=").removesuffix(";\n"))
    body["landingTraceSha256"]=TRACE_SHA
    pins.write_text("export const ensemblePins="+json.dumps(body,sort_keys=True)+";\n")
    app=root/"s1-app.mjs"
    src=one(app.read_text(), "const found=exploration?.history();if(!found)", """const found=exploration?.history();
 if(found?.trace){
   add(list,found.trace.label);add(list,found.trace.text);
   add(list,found.trace.evidence==='fictional_dev_simulation'?'Свидетельство из моделируемой истории дома.':'Наблюдение из проверенного проекта.');
   return;
 }
 if(!found)""")
    app.write_text(src)
    meta=json.loads((root/"build.json").read_text())
    meta["successorEntry"]["landingTracePinned"]=True
    meta["assets"]={p.relative_to(root).as_posix():digest(p) for p in sorted(root.rglob("*")) if p.is_file() and p!=root/"build.json"}
    (root/"build.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("legacy","output","terrain","index","receipt","wasm","trace"):p.add_argument(k,type=lambda s:Path(s).resolve())
    start(p.parse_args())
