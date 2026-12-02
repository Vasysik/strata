"""Clone the pinned A10 browser game and add a local-only, fail-closed successor entry."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
from stage_successor_renderer import patch_a02

PRISM_A07_SHA = "25097bc10ce35f61a7e9f5ee6c9e39a33de58023bb09c6d0837982df9696814f"
PRISM_TERRAIN_SHA = "67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c"
LEGACY_BUILD_SHA = "4c302e402912a3c95961c58a38ffd9c741049be7e17699200b4bd93cdbd4e6fb"
PIN_FIELDS = ("sceneSha256", "architectureSha256", "terrainSha256", "materialsSha256", "sourceModuleSha256")

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def one(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Exact pinned source anchor absent or ambiguous: {old[:90]}")
    return text.replace(old, new)

def stage(legacy, out, *, pins_path=None, input_dir=None, raw_pins_path=None, prism_terrain=None, prism_wasm=None, prism_wasm_sha=None):
    if out.exists():
        raise ValueError("Successor DEV stage must be a new directory")
    if digest(legacy / "build.json") != LEGACY_BUILD_SHA:
        raise ValueError("Not the exact legacy A10 regression package")
    build = json.loads((legacy / "build.json").read_text())
    actual = {p.relative_to(legacy).as_posix() for p in legacy.rglob("*") if p.is_file()}
    if actual != set(build["assets"]) | {"build.json"}:
        raise ValueError("Unexpected or missing legacy runtime files")
    if any((legacy / key).is_symlink() or digest(legacy / key) != sha for key, sha in build["assets"].items()):
        raise ValueError("Legacy asset integrity mismatch")
    pins = None
    if (pins_path is None) != (input_dir is None):
        raise ValueError("Successor input and out-of-band pins must be supplied together")
    if pins_path:
        pins = json.loads(pins_path.read_text())
        if pins.get("schema") != "strata-a10-successor-entry-pins-v1":
            raise ValueError("Invalid successor pins schema")
        for key in PIN_FIELDS:
            v = pins.get(key)
            if not isinstance(v, str) or len(v) != 64 or any(c not in "0123456789abcdef" for c in v):
                raise ValueError(f"Missing SHA-256 pin: {key}")
        for key, name in zip(PIN_FIELDS, ("scene.json", "architecture-receipt.json", "terrain-receipt.json", "materials-receipt.json", "source.mjs")):
            if digest(input_dir / name) != pins[key]:
                raise ValueError(f"Incorrect pinned successor input: {name}")
        if any(p.is_symlink() for p in input_dir.rglob("*")):
            raise ValueError("Successor input symlinks are not allowed")
    if raw_pins_path and pins_path:
        raise ValueError("Raw and fully admitted entry modes are mutually exclusive")
    raw_pins = None
    if raw_pins_path:
        if raw_pins_path.stat().st_size > 10000:
            raise ValueError("Raw producer pins exceed metadata bound")
        raw_pins = json.loads(raw_pins_path.read_text())
        if raw_pins.get("schema") != "strata-a10-raw-producer-v1":
            raise ValueError("Invalid raw producer pins")
    prism_pins = None
    if any((prism_terrain, prism_wasm, prism_wasm_sha)):
        if not all((prism_terrain, prism_wasm, prism_wasm_sha, raw_pins)) or pins:
            raise ValueError("Prism pilot needs exact raw pins, terrain, and independent WASM SHA")
        if not (0 < prism_terrain.stat().st_size <= 100000 and digest(prism_terrain) == PRISM_TERRAIN_SHA):
            raise ValueError("Wrong pilot terrain carrier")
        if (prism_wasm_sha != PRISM_A07_SHA or not 8 <= prism_wasm.stat().st_size <= 16*1024*1024 or
                digest(prism_wasm) != prism_wasm_sha or prism_wasm.read_bytes()[:8] != bytes.fromhex("0061736d01000000")):
            raise ValueError("Wrong pilot controller WASM")
        prism_pins = {"schema": "strata-a10-prism-pilot-v1", "terrainSha256": PRISM_TERRAIN_SHA, "physicsSha256": prism_wasm_sha}
    here = Path(__file__).resolve().parent
    runtime = (legacy / "runtime.mjs").read_text()
    runtime = one(runtime, "export async function openS1({canvas,scene}){",
                  """export async function openS1({canvas,scene,successor}){
 if(scene.stage==='dev-city-successor'||scene.stage==='dev-city-successor-prism'){
  const {SuccessorBlocked}=await import('./successor-entry.mjs');
  if(successor?.scene!==scene)throw new SuccessorBlocked('SUCCESSOR_SOURCE_MISSING','Откройте новый мир через проверенный DEV-вход.');
  const {openCity}=await import('./city-runtime.mjs');return openCity({canvas,scene,successor});
 }""")
    city = (legacy / "city-runtime.mjs").read_text()
    city = one(city, "export async function openCity({canvas,scene}){\n const source=await openCitySource(scene);",
               """export async function openCity({canvas,scene,successor}){
 if(scene.stage==='dev-city-successor-prism'){
  if(successor?.scene!==scene||typeof successor.openPrism!=='function')throw Error('Explicit local prism source required');
  return successor.openPrism({canvas});
 }
 const source=successor?await successor.openSource():await openCitySource(scene);""")
    city = one(city, """  const [admissionWasm,physicsWasm]=await Promise.all([readAsset('./physics/strata_a07_dev_admission.wasm',16*1024*1024,scene.physics.admissionSha256),readAsset('./physics/strata_a07_controller.wasm',16*1024*1024,scene.physics.controllerSha256)]);""",
               """  const readPhysics=(name,hash)=>successor?successor.readPhysics(name,hash):readAsset('./physics/'+name,16*1024*1024,hash);
  const [admissionWasm,physicsWasm]=await Promise.all([readPhysics('strata_a07_dev_admission.wasm',scene.physics.admissionSha256),readPhysics('strata_a07_controller.wasm',scene.physics.controllerSha256)]);""")
    city = one(city, """   metadata(){return {stage:'dev-city-offline',canonicalWorld:false,contextId:scene.contextId,sourceWorld:scene.sourceWorld,world:scene.contextId,citySha256:source.catalog.citySha256,grammarSha256:source.catalog.grammarSha256,planCount:Object.keys(source.catalog.plans).length,manifestVerified:true};},""",
               """   metadata(){return {stage:successor?'dev-city-successor':'dev-city-offline',canonicalWorld:false,contextId:scene.contextId,sourceWorld:scene.sourceWorld,world:scene.contextId,citySha256:source.catalog.citySha256,grammarSha256:source.catalog.grammarSha256,planCount:successor?initial.physics.plans.length:Object.keys(source.catalog.plans).length,manifestVerified:true};},
   createSuccessorExploration(bound){need(successor,'Only explicit successor mode');return source.createExploration(bound);},""")
    app = (legacy / "s1-app.mjs").read_text()
    app = one(app, "installReleaseMusic();", """const successorRequested=new URLSearchParams(location.search).get('world')==='dev-successor';
let successorEntry=null;
if(!successorRequested)installReleaseMusic();""")
    app = one(app, "let successorEntry=null;", "let successorEntry=null,prismPilot=false;")
    app = one(app, "function storageStatus(){", "function storageStatus(){ if(prismPilot){$('storage').textContent='Локальный DEV-пилот: блокнот и сеть отключены.';return;}")
    app = one(app, "function showMap(){showReleaseAtlas(run.feet,stored);",
              """function showMap(){if(successorRequested){
 if(successorEntry?.showMap(run.feet,stored)!==true)$('map-info').textContent='Карта нового мира не подключена. Старый атлас скрыт.';
 return;
 }showReleaseAtlas(run.feet,stored);""")
    old = """  const result=await fetch('./scene.json');if(!result.ok)throw Error('Общий пакет S1 отсутствует');
  const raw=await result.text();if(raw.length>1000000)throw Error('Scene metadata too large');const scene=JSON.parse(raw);
  const h=await fetch('./history.json');if(!h.ok)throw Error('A04 history absent');const data=await h.text();if(data.length>64*1024*1024)throw Error('History too large');
  const graph=JSON.parse(data);"""
    app = one(app, old, """  let scene,graph;
  if(successorRequested){
   $('release-notice').textContent='Локальный DEV-режим нового мира. Старый город не загружается.';
   const {prepareSuccessorEntry}=await import('./successor-entry.mjs');
   successorEntry=await prepareSuccessorEntry();scene=successorEntry.scene;prismPilot=scene.stage==='dev-city-successor-prism';
  }else{
   const result=await fetch('./scene.json');if(!result.ok)throw Error('Общий пакет S1 отсутствует');
   const raw=await result.text();if(raw.length>1000000)throw Error('Scene metadata too large');scene=JSON.parse(raw);
   const h=await fetch('./history.json');if(!h.ok)throw Error('A04 history absent');const data=await h.text();if(data.length>64*1024*1024)throw Error('History too large');
   graph=JSON.parse(data);
  }""")
    app = one(app, "runtime=await openS1({canvas,scene});", "runtime=await openS1({canvas,scene,successor:successorEntry});")
    app = one(app, "  if(scene.stage==='dev-city-offline'){", """  if(successorRequested){
   if(actual.stage!==scene.stage||actual.manifestVerified!==true||actual.canonicalWorld!==false||actual.contextId!==scene.contextId||actual.sourceWorld!==scene.sourceWorld||(prismPilot?actual.rawBuildingCount!==2:actual.planCount<1))throw Error('Проверка чанка нового мира не завершена.');
   const {cityModel}=await import('./city-exploration.mjs');model=cityModel;run=model.newRun();bound=actual;
   exploration=await runtime.createSuccessorExploration(bound);
  }else if(scene.stage==='dev-city-offline'){""")
    app = one(app, "runtime.pause();notebook=await runtime.openNotebook();stored=await notebook.pending();exploration.restore(stored);bootReady=true;", "runtime.pause();if(!prismPilot){notebook=await runtime.openNotebook();stored=await notebook.pending();exploration.restore(stored);}bootReady=true;")
    app = one(app, "ready:bootReady&&!!bound&&!!notebook", "ready:bootReady&&!!bound&&(!!notebook||prismPilot)")
    app = one(app, "  status(bound.canonicalWorld===false?", "  status(prismPilot?'Локальный DEV-пилот · 8 участков рельефа · 2 поворотных здания · без интерьеров, сети и игрового атласа':successorRequested?'Новый мир DEV · проверенное стартовое окно · offline':bound.canonicalWorld===false?")
    app = one(app, "error(e.message);$('play').disabled=true;", "error(e.code?e.code+': '+e.message:e.message);$('play').disabled=true;")
    index = one((legacy / "index.html").read_text(), '<p class="sub">Ранняя офлайн-версия', '<p id="release-notice" class="sub">Ранняя офлайн-версия')
    shutil.copytree(legacy, out)
    for name, contents in {"runtime.mjs":runtime, "city-runtime.mjs":city, "s1-app.mjs":app, "index.html":index}.items():
        (out / name).write_text(contents)
    for name in ("successor-entry.mjs", "generated-architecture.mjs", "raw-development-producer.mjs", "successor-prism-runtime.mjs"):
        shutil.copyfile(here / name, out / name)
    (out / "successor-entry-pins.mjs").write_text(
        "export const pins="+json.dumps(pins, sort_keys=True)+";\n"
        "export const rawPins="+json.dumps(raw_pins, sort_keys=True)+";\n"
        "export const prismPins="+json.dumps(prism_pins, sort_keys=True)+";\n")
    if input_dir:
        shutil.copytree(input_dir, out / "successor-input")
    if prism_pins:
        patch_a02(out)
        (out / "successor-input").mkdir()
        shutil.copyfile(prism_terrain, out / "successor-input" / "dev-terrain.json")
        shutil.copyfile(prism_wasm, out / "successor-input" / "a07-successor-prism.wasm")
    build["stage"] = "strata-successor-entry-local-dev"
    build["successorEntry"] = {"localOnly": True, "publicationAuthorized": False, "sourcePinned": pins is not None, "rawProducerPinned": raw_pins is not None, "prismPilotPinned": prism_pins is not None}
    build["assets"] = {p.relative_to(out).as_posix():digest(p) for p in sorted(out.rglob("*")) if p.is_file() and p != out / "build.json"}
    (out / "build.json").write_text(json.dumps(build, indent=2, sort_keys=True)+"\n")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("legacy", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--pins", type=Path)
    p.add_argument("--input-dir", type=Path)
    p.add_argument("--raw-pins", type=Path)
    p.add_argument("--prism-terrain", type=Path)
    p.add_argument("--prism-wasm", type=Path)
    p.add_argument("--prism-wasm-sha")
    a = p.parse_args()
    stage(a.legacy.resolve(), a.out.resolve(), pins_path=a.pins, input_dir=a.input_dir, raw_pins_path=a.raw_pins,
          prism_terrain=a.prism_terrain, prism_wasm=a.prism_wasm, prism_wasm_sha=a.prism_wasm_sha)
