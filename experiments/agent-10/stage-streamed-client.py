"""Assemble a playable streamed 004 regression from exact producer artifacts.
Successor city inputs are independently verified, never mislabeled as 004 geometry.
"""
import hashlib,json,shutil,sys
from pathlib import Path
site,a02,a03,a07,a04,a06,a09,evidence=map(Path,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def read(p):return json.loads(p.read_text())
def one(root,name,predicate=lambda p:True):
    matches=[p for p in root.rglob(name) if p.is_file() and predicate(p)]
    assert len(matches)==1,(name,matches)
    return matches[0]
def check(root,files):
    for k,h in files.items():
        p=(root/k).resolve()
        assert p.is_relative_to(root.resolve()) and p.is_file() and sha(p)==h,k
def copy(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dest)
build=read(site/"build.json")
world="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
assert build["world_id"]==world and build["network"]=="offline"
check(site,build["assets"])
# Exact A02 two-browser regression package, not its modified A10 runtime.
rp=one(a02,"build.json",lambda p:read(p).get("acceptance")=="A02-streaming-integration-candidate")
renderer=rp.parent
report=read(rp)
assert report["world_id"]==world
check(renderer,report["assets"])
assert blob(renderer/"render/renderer.js")=="beb5297ee844fedfb8498bc6f812b309fb9eede9"
for name in ("renderer.js","records.mjs","strata_a02.wasm"):
    copy(renderer/"render"/name,site/"render"/name)
# A03 complete receipt, exact A01 WASM and independent catalog.
receipt=one(a03,"SHA256SUMS.json")
tr=receipt.parent
checks=read(receipt)
assert len(checks)==277,len(checks)
check(tr,checks)
assert sha(tr/"catalog.json")=="36185274197400813378bbf606a11481c72713a43e343abbf6b59f33bb1ab653"
assert sha(tr/"strata_web.wasm")=="6d43df32f4042691192eb3e7b966d5fe91eedc633e7eaa206959de98d521b714"
assert sha(tr/"world-stream.mjs")=="aaeb31f0e11e2756ce22c871980828b0dbcce289df7f4bff712af30269476255"
assert blob(tr/"terrain-stream.mjs")=="48fe16055da395617e24966458416f87205d3581"
assert (tr/"manifest.bin").read_bytes()==(site/"manifest.bin").read_bytes()
for name in ("catalog.json","manifest.bin","records.mjs","terrain-stream.mjs","world-stream.mjs","strata_web.wasm"):
    copy(tr/name,site/"terrain"/name)
pages=list((tr/"pages").glob("*.bin"));assert len(pages)==256
for p in pages:copy(p,site/"terrain/pages"/p.name)
# Approved existing A07 v2 WASM and matching browser adapter.
wasm=one(a07,"strata_a07_controller.wasm",lambda p:p.parent.name=="physics-site")
assert sha(wasm)=="61f5710046ff48a88dc8ce2f7e08592baea9040f91ac36d93d12194a3a47061e"
assert blob(wasm.parent/"scene.mjs")=="813de3d0549cbe95cc5087332fd9e12c9618be7a"
for name in ("scene.mjs","strata_a07_controller.wasm"):
    copy(wasm.parent/name,site/"physics"/name)
assert sha(a09)=="667b922db4794f02379f66f17b818303448175d90ba3eaada3201af5531b6225"
copy(a09,site/"storage/world-notebook.mjs")
# The successor export is intentionally NOT mounted under official 004.
city=one(a04,"city.json")
cityhash=sha(city)
assert cityhash=="94f0f42761ae6a3e0b3b259f5785c41c80789dd6f20210d68532fe1655dc994c"
d=read(city);assert d["canonical_world"] is False and d["source_world"]==world
lots={l["id"]:l for t in d["frames"][-1]["towns"] for l in t["lots"]}
roads={l["id"]:l for t in d["frames"][-1]["towns"] for l in t["streets"]}
assert len(lots)==63 and len(roads)==50 and len(d["events"])==208
material=one(a06,"city-materials.json")
m=read(material);assert m["canonical_world"] is False and m["source_world"]==world and m["source_city_sha256"]==cityhash and not m["bindings"]
profiles={p["parcel"]:p for p in m["profiles"]}
assert set(profiles)==set(lots) and len(profiles)==63
assert {p["id"] for p in m["roads"]}==set(roads)
for k,p in profiles.items():
    l=lots[k];assert p["building"]==l["building"] and p["history"]==l["event"] and p["abandoned"]==l["abandoned"]
    for f,h,n in (("albedo.rgba","albedo_sha256",332928),("roughness.r8","roughness_sha256",83232)):
        path=material.parent/"lots"/k/f
        assert path.stat().st_size==n and sha(path)==p[h],k
assert (tr/"city-support/city.json").read_bytes()==city.read_bytes()
evidence.mkdir(parents=True,exist_ok=True)
(evidence/"city-intake.json").write_text(json.dumps({"canonical_world":False,"source_world":world,"citySha256":cityhash,"lots":63,"streets":50,"events":208,"materialCatalogSha256":sha(material),"materialProfiles":63,"actualBuildingPlans":0,"blocked":"A05 actual geometry/engineering and A01 versioned codec handoff missing"},indent=2))
# Preserve exact canonical records and archive provenance. Recompute client-only receipt.
bundle=read(site/"bundle.json")
for k in bundle["files"]:
    bundle["files"][k]=sha(site/k)
(site/"bundle.json").write_text(json.dumps(bundle,indent=2))
build["streaming"]={"scope":"actual 004, original building remains resident, 25 admitted terrain tiles plus required support","A01":"f888600d76a99569b3b8666d86a56a1425385125","A02":"2a9454dce2c9524713b254ee45e3f31e29013e8b","A03":"e3ae742a9b0fb60af4fa270429aa25c88fe28cf9","A07":"bde3edff4603b2811162d73a6c5457e349dfe683","A09":"db89edc4b37afbb7017e75fd8f53aa3c432f63f3","artifacts":[15556799428,15556991807,15556238166,15557755114]}
build["assets"]={p.relative_to(site).as_posix():sha(p) for p in sorted(site.rglob("*")) if p.is_file() and p.name!="build.json" and "legacy" not in p.relative_to(site).parts}
(site/"build.json").write_text(json.dumps(build,indent=2))
print("A10 assembled actual streamed 004 with",len(build["assets"]),"verified files; actual successor inputs 63 lots/63 material profiles, 0 supplied plans")
