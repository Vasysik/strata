"""Clone exact shared STRATA player into an isolated local AGC2 cluster stage."""
import argparse
import json
from pathlib import Path
import shutil
from stage_successor_entry import stage, digest, one, PRISM_TERRAIN_SHA
from stage_successor_renderer import patch_a02
from stage_agc2_renderer import patch_agc2

INDEX_SHA="954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da"
A07_SHA="91fdc0f9eccb15dd1e4a7d9450334560b0112255eb93dc5a4f4197550d39cef4"

def build(legacy, out, terrain, index, wasm):
    for source, expected, max_len in ((terrain,PRISM_TERRAIN_SHA,100000),(index,INDEX_SHA,32000),(wasm,A07_SHA,16*1024*1024)):
        if not 0<source.stat().st_size<=max_len or digest(source)!=expected:
            raise ValueError(f"Exact AGC2 source identity mismatch: {source.name}")
    stage(legacy,out)
    patch_a02(out);patch_agc2(out)
    here=Path(__file__).parent
    for name in ("successor-agc2-source.mjs","successor-agc2-runtime.mjs"):
        shutil.copyfile(here/name,out/name)
    source=out/"successor-input";source.mkdir()
    for path,name in ((terrain,"dev-terrain.json"),(index,"agc2-cluster-index.json"),(wasm,"agc2.wasm")):
        shutil.copyfile(path,source/name)
    # No parcel bodies are staged or bundled. The clean certified producer serves each on request.
    pins={"schema":"strata-a10-agc2-player-v1","indexSha256":INDEX_SHA,
          "terrainSha256":PRISM_TERRAIN_SHA,"physicsSha256":A07_SHA}
    (out/"agc2-pins.mjs").write_text("export const clusterPins="+json.dumps(pins, sort_keys=True)+";\n")
    entry=out/"successor-entry.mjs"
    src="import {clusterPins} from './agc2-pins.mjs';\n"+entry.read_text()
    src=one(src," if(!rootPins&&rawProducerPins){", """ if(!rootPins&&!rawProducerPins&&clusterPins){
  const {makeAgc2Entry}=await import('./successor-agc2-runtime.mjs');
  return makeAgc2Entry({pins:clusterPins,pageURL,fetchAsset});
 }
 if(!rootPins&&rawProducerPins){""")
    entry.write_text(src)
    runtime=out/"runtime.mjs"
    runtime.write_text(one(runtime.read_text(),"scene.stage==='dev-city-successor'||scene.stage==='dev-city-successor-prism'",
                          "scene.stage==='dev-city-successor'||scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-agc2'"))
    city=out/"city-runtime.mjs"
    city.write_text(one(city.read_text(),"if(scene.stage==='dev-city-successor-prism'){",
                       "if(scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-agc2'){"))
    app=out/"s1-app.mjs"
    src=app.read_text()
    src=one(src,"prismPilot=scene.stage==='dev-city-successor-prism';",
            "prismPilot=scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-agc2';")
    src=one(src,"(prismPilot?actual.rawBuildingCount!==2:actual.planCount<1)",
            "(prismPilot?actual.rawBuildingCount!==(scene.stage==='dev-city-successor-agc2'?23:2):actual.planCount<1)")
    src=one(src,"Локальный DEV-пилот · 8 участков рельефа · 2 поворотных здания · без интерьеров, сети и игрового атласа",
            "Локальный DEV · 37 участков в индексе, активное окно меняется по ходу движения · без канонических интерьеров и сети")
    app.write_text(src)
    build_meta=json.loads((out/"build.json").read_text())
    build_meta["stage"]="strata-successor-agc2-entry-local-dev"
    build_meta["successorEntry"]["agc2Pinned"]=True
    build_meta["assets"]={p.relative_to(out).as_posix():digest(p) for p in sorted(out.rglob("*")) if p.is_file() and p!=out/"build.json"}
    (out/"build.json").write_text(json.dumps(build_meta,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("legacy","output","terrain","index","wasm"):p.add_argument(name,type=Path)
    a=p.parse_args()
    build(a.legacy.resolve(),a.output.resolve(),a.terrain.resolve(),a.index.resolve(),a.wasm.resolve())
