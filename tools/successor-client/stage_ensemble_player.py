"""Stage the same shared STRATA player with the separate post-A07 AGC3 pins; no legacy fallback."""
import argparse
import json
from pathlib import Path
import shutil
from stage_successor_entry import stage, digest, one, PRISM_TERRAIN_SHA
from stage_successor_renderer import patch_a02
from stage_agc2_renderer import patch_agc2

INDEX_SHA="188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3"
STYLE_SHA="78720d73571b06d2bb21b2455150daae8f7bc8f2be14efd246cba3248e35763d"
WINDOWS={"-11":{"x0":-1100,"x1":-970,"count":23,"tiles":4},
         "-10":{"x0":-1000,"x1":-880,"count":22,"tiles":5},
         "-9":{"x0":-900,"x1":-700,"count":4,"tiles":5}}
HERE=Path(__file__).parent

def stage_projection(out):
    renderer=out/"render/renderer.js"
    rec=out/"render/records.mjs"
    prism=out/"render/successor-prism-render.mjs"
    src=renderer.read_text()
    old='["DEV-PRISM-v1","DEV-PRISM-CLUSTER-v2"]'
    if src.count(old)!=2:
        raise ValueError("Unexpected A02 visual audit/render identities")
    renderer.write_text(src.replace(old,'["DEV-PRISM-v1","DEV-PRISM-CLUSTER-v2","DEV-PRISM-ENSEMBLE-v1"]'))
    rec.write_text(one(rec.read_text(),"export async function projectScene(w, spec) {","""export async function projectScene(w, spec) {
    if(spec?.successorEnsemble){
        const {projectEnsemble}=await import("./successor-ensemble-render.mjs");
        return projectEnsemble(w,spec,projectScene);
    }"""))
    src=one(prism.read_text(),"export function exterior(m){",
             "export function exterior(m,{materialId=MATERIAL_ID,maxFaces=4096}={}){")
    src=one(src,"faces.length<=4096","faces.length<=maxFaces")
    src=one(src,"Object.hasOwn(MATERIAL_ID,tag)","Object.hasOwn(materialId,tag)")
    src=one(src,"...n,MATERIAL_ID[tag]","...n,materialId[tag]")
    prism.write_text(src)
    for name in ("successor-ensemble-render.mjs","successor-ensemble-street.mjs"):
        shutil.copyfile(HERE/name,out/"render"/name)

def build(legacy,out,terrain,index,receipt,wasm,wasm_sha):
    import re
    if not re.fullmatch(r"[a-f0-9]{64}",wasm_sha):
        raise ValueError("Require independent actual AGC3 A07 WASM receipt")
    for p,expected,cap in ((terrain,PRISM_TERRAIN_SHA,100000),(index,INDEX_SHA,64000),
                            (receipt,STYLE_SHA,64000),(wasm,wasm_sha,16*1024*1024)):
        if not 0<p.stat().st_size<=cap or digest(p)!=expected:
            raise ValueError(f"Exact AGC3 input pin rejected: {p.name}")
    stage(legacy,out)
    patch_a02(out);patch_agc2(out);stage_projection(out)
    for name in ("successor-agc2-source.mjs","successor-agc2-runtime.mjs",
                 "successor-ensemble-source.mjs","successor-ensemble-runtime.mjs","successor-landing-trace.mjs"):
        shutil.copyfile(HERE/name,out/name)
    source=out/"successor-input";source.mkdir()
    for path,name in ((terrain,"dev-terrain.json"),(index,"agc3-ensemble-index.json"),
                      (receipt,"agc3-ensemble-receipt.json"),(wasm,"agc3.wasm")):
        shutil.copyfile(path,source/name)
    pins={"schema":"strata-a10-agc3-ensemble-local-v1","indexSha256":INDEX_SHA,"receiptSha256":STYLE_SHA,
          "terrainSha256":PRISM_TERRAIN_SHA,"physicsSha256":wasm_sha,"streetSha256":"dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c","windows":WINDOWS}
    (out/"ensemble-pins.mjs").write_text("export const ensemblePins="+json.dumps(pins,sort_keys=True)+";\n")
    entry=out/"successor-entry.mjs"
    src="import {ensemblePins} from './ensemble-pins.mjs';\n"+entry.read_text()
    anchor=" if(!rootPins&&rawProducerPins){"
    src=one(src,anchor,""" if(!rootPins&&!rawProducerPins){
  const {makeEnsembleEntry}=await import('./successor-ensemble-runtime.mjs');
  return makeEnsembleEntry({pins:ensemblePins,pageURL,fetchAsset});
 }
"""+anchor)
    entry.write_text(src)
    runtime=out/"runtime.mjs"
    runtime.write_text(one(runtime.read_text(),"scene.stage==='dev-city-successor'||scene.stage==='dev-city-successor-prism'",
                          "scene.stage==='dev-city-successor'||scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-agc3'"))
    city=out/"city-runtime.mjs"
    city.write_text(one(city.read_text(),"if(scene.stage==='dev-city-successor-prism'){",
                       "if(scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-agc3'){"))
    app=out/"s1-app.mjs"
    src=one(app.read_text(),"prismPilot=scene.stage==='dev-city-successor-prism';",
            "prismPilot=scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-agc3';")
    src=one(src,"(prismPilot?actual.rawBuildingCount!==2:actual.planCount<1)",
            "(prismPilot?actual.rawBuildingCount!==(scene.firstWindowParcels??2):actual.planCount<1)")
    src=one(src,"Локальный DEV-пилот · 8 участков рельефа · 2 поворотных здания · без интерьеров, сети и игрового атласа",
            "Локальный DEV · квартал из 37 участков · без сетевого режима")
    app.write_text(src)
    meta=json.loads((out/"build.json").read_text())
    meta["stage"]="strata-successor-agc3-ensemble-entry-local-dev"
    meta["successorEntry"]["ensemblePinned"]=True
    meta["assets"]={p.relative_to(out).as_posix():digest(p) for p in sorted(out.rglob("*")) if p.is_file() and p!=out/"build.json"}
    (out/"build.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("legacy","output","terrain","index","receipt","wasm"):p.add_argument(name,type=Path)
    p.add_argument("--a07-sha256",required=True)
    a=p.parse_args()
    build(a.legacy.resolve(),a.output.resolve(),a.terrain.resolve(),a.index.resolve(),
          a.receipt.resolve(),a.wasm.resolve(),a.a07_sha256)
