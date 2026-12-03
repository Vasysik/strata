"""Assemble the single A10 city entry. No old-city profile rebinding or fixture.
The terrain page is a new exact A06 v3 output using a real source A03 query.
Its A10 visual policy is explicitly pending A06/A00 review, not canonical history."""
import hashlib,json,shutil,subprocess,sys
from pathlib import Path
from collections import Counter
geometry,intake,base,a01,a03,a02,a07,a09,mat,out=map(Path,sys.argv[1:])
here=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
def copy(p,q):
    assert p.is_file() and not p.is_symlink(),p
    q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)
def one(p,n):
    x=[q for q in p.rglob(n) if q.is_file()];assert len(x)==1,(p,n,x);return x[0]
def check(root,files):
    for k,h in files.items():
        p=(root/k).resolve();assert p.is_relative_to(root.resolve()) and sha(p)==h,k
c=load(intake/"city-catalog.json");ctx=c["contextId"];world=c["sourceWorld"];city=c["citySha256"]
assert c["canonicalWorld"] is False and len(c["plans"])==63
assert sha(geometry/"city.json")==city and sha(geometry/"grammar.txt")==c["grammarSha256"]
assert sha(geometry/"context/context.bin")==c["descriptorSha256"]
assert sha(geometry/"SHA256SUMS.json")==c["geometryReceipt"];check(geometry,load(geometry/"SHA256SUMS.json"))
assert hashlib.sha256(b"STRATA/world/C1\0"+(geometry/"context/dev-manifest.bin").read_bytes()).hexdigest()==ctx
assert sha(base/"build.json")=="adaa916523e1cbd12de2bd61ad35ae115f4b79faf3c87e0ed9236bd9702e86d8"
b=load(base/"build.json");check(base,b["assets"]);assert b["world_id"]==world
assert (geometry/"source-manifest.bin").read_bytes()==(base/"manifest.bin").read_bytes()
tr=one(a03,"SHA256SUMS.json").parent;check(tr,load(tr/"SHA256SUMS.json"))
assert sha(tr/"catalog.json")=="36185274197400813378bbf606a11481c72713a43e343abbf6b59f33bb1ab653"
assert (tr/"manifest.bin").read_bytes()==(base/"manifest.bin").read_bytes()
assert sha(a01/"strata_web.wasm")=="1c04be667180dd9c9c99169aae6cf8790459f54ba4c3a712a999924e6152bcc6"
assert sha(a01/"development.mjs")=="08d9a541ad4afd12368b499c3f911131b9040c3f89ddd284da22dd4b54a662c5"
m=load(mat/"city-materials.json");assert m["canonical_world"] is False and m["source_world"]==world and m["source_city_sha256"]==city and m["bindings"]==[]
profiles={p["parcel"]:p for p in m["profiles"]};assert set(profiles)==set(c["plans"]) and len(profiles)==63
receipt=load(mat/"terrain/receipt.json")
assert receipt["scope"]=="terrain-v1" and receipt["sourceHashes"]==[] and receipt["canonicalWorld"] is False and receipt["sourceWorld"]==world and receipt["sourceCitySha256"]==city and receipt["descriptorSha256"]==c["descriptorSha256"]
assert sha(mat/receipt["albedo"])==receipt["albedoSha256"] and sha(mat/receipt["roughness"])==receipt["roughnessSha256"] and sha(mat/"terrain/source-terrain-query.c1")==receipt["querySha256"]
out.mkdir(parents=True,exist_ok=False)
for n in ["s1-app.mjs","s1-state.mjs","s1-input.mjs","audio.mjs","district-exploration.mjs","city-exploration.mjs","city-source.mjs","city-runtime.mjs","district-stream.mjs","world-notes.mjs","runtime.mjs","regression-stream.mjs","s1-route-tracker.mjs","s1-gpu-audit.mjs","s1-notebook.mjs"]:
    copy(here/n,out/n)
copy(here/"s1.html",out/"index.html")
for n in ["manifest.bin","generator.txt","params.txt"]:copy(base/n,out/n)
for p,n in [(geometry/"context/context.bin","context.bin"),(geometry/"context/dev-manifest.bin","dev-manifest.bin"),(geometry/"grammar.txt","grammar.txt"),(geometry/"city.json","history.json"),(geometry/"road-surface.json","road-surface.json"),(intake/"city-catalog.json","city-catalog.json")]:copy(p,out/n)
for n in ["catalog.json","manifest.bin","records.mjs","terrain-stream.mjs"]:copy(tr/n,out/"terrain"/n)
copy(a01/"strata_web.wasm",out/"terrain/strata_web.wasm");copy(a01/"world-stream.mjs",out/"terrain/world-stream.mjs")
for p in (tr/"pages").glob("*.bin"):copy(p,out/"terrain/pages"/p.name)
assert len(list((out/"terrain/pages").glob("*.bin")))==256
for n in ["renderer.js","records.mjs","camera.mjs","scene-loader.mjs","road-surface.mjs"]:copy(a02/n,out/"render"/n)
copy(a02/"target/wasm32-unknown-unknown/release/strata_a02.wasm",out/"render/strata_a02.wasm")
copy(a01/"development.mjs",out/"render/development.mjs")
for n in ["scene.mjs","development-physics.mjs","strata_a07_controller.wasm","strata_a07_dev_admission.wasm"]:copy(a07/"runtime"/n,out/"physics"/n)
for n in ["outbox.mjs","strata_a09_signed_log.wasm"]:copy(base/"storage"/n,out/"storage"/n)
copy(a09,out/"storage/world-notebook.mjs")
assert sha(a09)=="667b922db4794f02379f66f17b818303448175d90ba3eaada3201af5531b6225"
copy(mat/"district-materials.mjs",out/"materials/district-materials.mjs");copy(mat/"city-materials.json",out/"materials/city-materials.json")
for n in ["albedo.rgba","roughness.r8","source-terrain-query.c1","receipt.json"]:copy(mat/"terrain"/n,out/"materials/terrain"/n)
dump(out/"materials/terrain-materials.json",{**receipt,"contextId":ctx})
bindings={}
for parcel,p in sorted(c["plans"].items()):
    profile=profiles[parcel]
    assert (profile["building"],profile["history"],profile["build_event"])==(p["sourceBuilding"],p["stateEvent"],p["construction"])
    assert profile["source_city_sha256"]==city and profile["source_world"]==world and profile["canonical_world"] is False
    folder=geometry/"buildings"/parcel;dest=out/"city-buildings"/parcel
    assert sha(folder/"plan.dev")==p["planSha256"] and sha(folder/"colliders.pack")==p["colliderSha256"]
    copy(folder/"plan.dev",dest/"plan.dev");copy(folder/"colliders.pack",dest/"colliders.pack")
    for v in p["meshes"]:
        assert sha(folder/v["file"])==v["rawSha256"];copy(folder/v["file"],dest/v["file"])
    for n,key,size in [("albedo.rgba","albedo_sha256",332928),("roughness.r8","roughness_sha256",83232)]:
        src=mat/"lots"/parcel/n;assert sha(src)==profile[key] and src.stat().st_size==size
        copy(src,out/"materials/lots"/parcel/n)
    copy(mat/"lots"/parcel/"profile.json",out/"materials/lots"/parcel/"profile.json")
    bindings[p["sourceHash"]]={"parcel":parcel,"sourceBuilding":p["sourceBuilding"],"stateEvent":p["stateEvent"],"construction":p["construction"],"albedoSha256":profile["albedo_sha256"],"roughnessSha256":profile["roughness_sha256"]}
dump(out/"materials/plan-bindings.json",{"contextId":ctx,"sourceCitySha256":city,"canonicalWorld":False,"bindings":bindings})
scene={"stage":"dev-city-offline","canonicalWorld":False,"contextId":ctx,"sourceWorld":world,"citySha256":city,"grammarSha256":c["grammarSha256"],"descriptorSha256":c["descriptorSha256"],"catalogSha256":sha(out/"city-catalog.json"),"sourceManifestSha256":sha(out/"manifest.bin"),"devManifestSha256":sha(out/"dev-manifest.bin"),"codecWasmSha256":sha(out/"terrain/strata_web.wasm"),"terrainCatalogSha256":sha(out/"terrain/catalog.json"),"roadSha256":sha(out/"road-surface.json"),"materials":{"indexSha256":sha(out/"materials/city-materials.json"),"terrainReceiptSha256":sha(out/"materials/terrain-materials.json"),"bindingsSha256":sha(out/"materials/plan-bindings.json")},"physics":{"admissionSha256":sha(out/"physics/strata_a07_dev_admission.wasm"),"controllerSha256":sha(out/"physics/strata_a07_controller.wasm")}}
dump(out/"scene.json",scene)
dump(out/"build.json",{"stage":"dev-city-offline","network":"offline","canonicalWorld":False,"contextId":ctx,"sourceWorld":world,"citySha256":city,"grammarSha256":c["grammarSha256"],"commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),"actualBuildingPlans":63,"geometryReceipt":c["geometryReceipt"],"acceptance":"pending-browser-route-and-A06/A00-material-policy-review","sourceArtifacts":{"A01":15558908868,"A03":15556991807,"A04":15593211974,"A05":15591599822,"A07":15593603485,"004":15554383794},"sourceCommits":{"A02":"f32ba3a80a9c3495f234a351107ec29dccdf904f","A06":"9309ae6484638be3c68966c82b4cccc15cef6b8f","A09":"db89edc4b37afbb7017e75fd8f53aa3c432f63f3"},"assets":{p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob("*")) if p.is_file()}})
print("ACTUAL CITY PACKAGE: 63 plan-bound revised A06 pages, separate source terrain, one index.html, pending browser route")
