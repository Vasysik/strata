"""Stage actual HCL1 in the shared real player; no baseline fallback or parallel uncut tile."""
import argparse
import json
from pathlib import Path
import shutil
from stage_successor_entry import stage,digest,one
from stage_successor_renderer import patch_a02
from stage_agc2_renderer import patch_agc2
from stage_ensemble_player import stage_projection
PINS={
 "dev-terrain.json":"67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c",
 "hillside-cut.json":"c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9",
 "hillside-lower.json":"0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b",
 "hillside-upper.json":"fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305",
 "hcl1.wasm":"ed5deaa05b2e98b1f1ec97836a7096b62db6ddfd47d1ae72a9ee302a9db69662",
}
def build(a):
    source=zip(PINS,(a.terrain,a.cut,a.lower,a.upper,a.wasm))
    source=list(source)
    for n,p in source:
        if digest(p)!=PINS[n]:
            raise ValueError("Exact HCL1 source mismatch: "+n)
    out=a.output
    stage(a.legacy,out)
    patch_a02(out);patch_agc2(out);stage_projection(out)
    here=Path(__file__).parent
    for f in ("hillside-source.mjs","hillside-runtime.mjs","hillside-projection.mjs","successor-agc2-runtime.mjs","successor-agc2-source.mjs"):
        shutil.copyfile(here/f,out/f)
    sub=out/"successor-input";sub.mkdir()
    for n,p in source:shutil.copyfile(p,sub/n)
    entry=out/"successor-entry.mjs"
    entry.write_text(one(entry.read_text()," if(!rootPins&&rawProducerPins){",""" if(!rootPins&&!rawProducerPins){
  const {makeHillsideEntry}=await import('./hillside-runtime.mjs');
  return makeHillsideEntry({pageURL,fetchAsset});
 }
 if(!rootPins&&rawProducerPins){"""))
    rec=out/"render/records.mjs"
    rec.write_text(one(rec.read_text(),"export async function projectScene(w, spec) {","""export async function projectScene(w, spec) {
    if(spec?.hillside){
        const {projectHillside}=await import("../hillside-projection.mjs");
        return projectHillside(w,spec.hillside,projectScene);
    }"""))
    for fn in ("s1-app.mjs","runtime.mjs","city-runtime.mjs"):
        p=out/fn
        src=one(p.read_text(),"scene.stage==='dev-city-successor-prism'","(scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-hcl1')")
        if fn=="s1-app.mjs":
            src=one(src,"Локальный DEV-пилот · 8 участков рельефа · 2 поворотных здания · без интерьеров, сети и игрового атласа",
                "Локальный DEV · склон, дом и подвальный этаж · без сетевого режима")
        p.write_text(src)
    renderer=out/"render/renderer.js"
    renderer.write_text(one(renderer.read_text(),'c.kind===10?1:c.kind==="successor-exterior"?2:c.kind==="road"?3:0',
        '(c.kind===10||c.kind==="hillside-cut")?1:c.kind==="successor-exterior"?2:c.kind==="road"?3:0'))
    meta=json.loads((out/"build.json").read_text())
    meta["stage"]="strata-successor-hcl1-linked-cut-local-dev"
    meta["assets"]={f.relative_to(out).as_posix():digest(f) for f in sorted(out.rglob("*")) if f.is_file() and f!=out/"build.json"}
    (out/"build.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("legacy","output","terrain","cut","lower","upper","wasm"):p.add_argument(k,type=lambda p:Path(p).resolve())
    build(p.parse_args())
