"""Stage exact A10 game and isolated codec test inputs, not a city release."""
import hashlib,json,csv,shutil,sys,struct
from pathlib import Path
src,site,actual,a01,materials,fixture,wasm=map(Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rawsha=lambda b:hashlib.sha256(b).hexdigest()
b=json.loads((site/"build.json").read_text())
assert b["commit"]=="8258bd920b40f86436ad121f01822ec0689d59ed"
for k,v in b["assets"].items():assert sha(site/k)==v,k
assert (a01/"source.txt").read_text().strip()=="6ca5d952ff516030e6efe0f88d2a5964eb4bdb3d"
assert sha(a01/"strata_web.wasm")=="1c04be667180dd9c9c99169aae6cf8790459f54ba4c3a712a999924e6152bcc6"
assert sha(a01/"development.mjs")=="08d9a541ad4afd12368b499c3f911131b9040c3f89ddd284da22dd4b54a662c5"
assert sha(a01/"development-native.txt")=="defc83fd4dff3dd8d4883fdc98a2445e7ec11cd5738a7f95abf70aa70a7efc4c"
h=json.loads((actual/"hashes.json").read_text());assert len(h)==220 and all(sha(actual/k)==v for k,v in h.items())
mh=json.loads((materials/"hashes.json").read_text());assert all(sha(materials/k)==v for k,v in mh.items())
for n in ["renderer.js","records.mjs","scene-loader.mjs","dev-runtime-test.mjs"]:shutil.copyfile(src/n,site/"render"/n)
shutil.copyfile(a01/"development.mjs",site/"render/development.mjs")
shutil.copyfile(wasm,site/"render/strata_a02.wasm")
qa=site/"render/qa";qa.mkdir()
shutil.copyfile(a01/"strata_web.wasm",qa/"a01.wasm")
shutil.copyfile(a01/"development/context.bin",qa/"actual-context.bin")
shutil.copytree(fixture,qa/"fixture")
m=json.loads((a01/"development/development.json").read_text());world=m["source_world"];ctx=m["context_id"]
assert (actual/"genesis/manifest.bin").read_bytes()==(a01/"development/context.bin").read_bytes()[8:168]
base=json.loads((site/"render/scene.json").read_text())
# QA-only scope uses actual A06 bytes to exercise texture upload; it is NOT
# a producer-approved terrain material binding or successor visual acceptance.
atlas={**base["atlas"],"scope":"terrain-v1","sourceHashes":[],"terrainWorldId":world,"canonicalWorld":False,"worldId":ctx,"provenanceSha256":sha(site/"render/scene.json"),"qaTestOnly":True}
atlas.pop("sourceHash",None)
rows=[]
for side in ("west","east"):
 raw=(actual/"terrain"/f"{side}-0.bin").read_bytes()
 for i,r in enumerate(csv.DictReader((actual/"terrain"/f"{side}-0.csv").open())):
  x,z=int(r["cx"]),int(r["cz"])
  if not (0<=x<=4 and 15<=z<=19):continue
  data=raw[i*1057:(i+1)*1057];assert rawsha(b"STRATA/record/C1\0"+struct.pack("<H",10)+data)==r["hash"]
  path=f"qa/tile-{x}-{z}.bin";(site/"render"/path).write_bytes(data)
  near=2<=x<=3 and 16<=z<=17
  rows.append(dict(kind=10,schema=1,path=path,sourceHash=r["hash"],near=near,renderLod=0 if near else 1))
assert len(rows)==25
dev=dict(schema="strata-a02-dev-city-scene-v1",worldId=ctx,manifest=base["manifest"],development=dict(contextId=ctx,sourceWorldId=world,context="qa/actual-context.bin",wasm="qa/a01.wasm"),records=rows,atlas=atlas,camera={**base["camera"],"worldId":ctx},qaTestOnly=True)
(site/"render/qa-natural.json").write_text(json.dumps(dev))
old={**dev,"schema":"strata-a02-s1-scene-v1","worldId":world,"camera":base["camera"],"atlas":{**atlas,"worldId":world}}
old.pop("development");(site/"render/qa-c1-natural.json").write_text(json.dumps(old))
fv=dict(line.split("=",1) for line in (fixture/"vectors.txt").read_text().splitlines())
gold=json.loads(json.dumps(dev));gold["worldId"]=fv["context_id"];gold["manifest"]="qa/fixture/source.bin";gold["development"]={**dev["development"],"contextId":fv["context_id"],"sourceWorldId":fv["source_world"],"context":"qa/fixture/context.bin","colliders":[]}
gold["atlas"]={**atlas,"worldId":fv["context_id"],"terrainWorldId":fv["source_world"]}
gold["records"]=[dict(kind=10,schema=1,path=f"qa/fixture/tile{i}.bin",sourceHash=fv[f"tile{i}"],near=i==0,renderLod=i) for i in range(2)]
profile=json.loads((materials/"city/city-materials.json").read_text())["profiles"][0]
lot=materials/"city/lots"/profile["parcel"]
for n in ["albedo.rgba","roughness.r8"]:shutil.copyfile(lot/n,qa/("test-"+n))
gold["materialPages"]=[]
for i in range(2):
 gold["records"].append(dict(kind=6,schema=2,path=f"qa/fixture/mesh{i}.bin",sourceHash=fv[f"plan{i}"],meshHash=fv[f"mesh{i}"],near=i==0,source=dict(kind=4,schema=2,path=f"qa/fixture/plan{i}.bin")))
 gold["development"]["colliders"].append(dict(kind=7,schema=2,sourceHash=fv[f"plan{i}"],colliderHash=fv[f"collider{i}"],path=f"qa/fixture/collider{i}.bin"))
 page={**base["atlas"],"worldId":fv["context_id"],"canonicalWorld":False,"sourceHashes":[fv[f"plan{i}"]],"scope":"district-v1","qaTestOnly":True}
 page.pop("sourceHash",None)
 if i==1:page.update(albedo="qa/test-albedo.rgba",roughness="qa/test-roughness.r8",albedoSha256=sha(qa/"test-albedo.rgba"),roughnessSha256=sha(qa/"test-roughness.r8"))
 gold["materialPages"].append(page)
gold["camera"]={"worldId":fv["context_id"],"eyeCm":[-500,170,700],"yawCd":9000,"pitchCd":0}
(site/"render/qa-codec-fixture.json").write_text(json.dumps(gold))
(site/"original-build.json").write_text(json.dumps(b,indent=2))
b["acceptance"]="A02 codec/terrain runtime QA only; not successor game"
b["assets"]={p.relative_to(site).as_posix():sha(p) for p in site.rglob("*") if p.is_file() and p.name!="build.json"}
(site/"build.json").write_text(json.dumps(b,indent=2))
print("Verified exact A10, A01, A03 and A06 inputs; staged 25 actual natural tiles and explicit two-plan A01 codec fixture")
