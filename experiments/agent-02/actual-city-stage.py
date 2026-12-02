"""Actual A05/A03 coverage tests in the A10 client. Old A06 pages are QA-only:
source city digest mismatch prevents a production binding. No city generation."""
import csv,hashlib,json,shutil,struct,sys,collections
from pathlib import Path
src,site,actual,codec,city,mat,wasm=map(Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rawsha=lambda b:hashlib.sha256(b).hexdigest()
tsv=lambda p:list(csv.DictReader(p.open(),delimiter="\t"))
for root,name,n in [(actual,"hashes.json",220),(city,"SHA256SUMS.json",898),(mat,"hashes.json",262)]:
 h=json.loads((root/name).read_text());assert len(h)==n and all(sha(root/k)==v for k,v in h.items()),root
assert sha(city/"context/context.bin")=="d0d1c0dfb3c6edc171e2bd6546130110ed9ea1dbf295a3dbd7f36fe546dbfd3a"
d=json.loads((city/"context/development.json").read_text());ctx=d["context_id"];world=d["source_world"]
assert ctx=="23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70" and d["source_city_sha256"]==sha(city/"city.json") and d["grammar_receipt_sha256"]==sha(city/"grammar.txt")
assert (city/"source-manifest.bin").read_bytes()==(actual/"genesis/manifest.bin").read_bytes()==(city/"context/context.bin").read_bytes()[8:168]
b=json.loads((site/"build.json").read_text());assert b["commit"]=="8258bd920b40f86436ad121f01822ec0689d59ed"
for k,v in b["assets"].items():assert sha(site/k)==v,k
assert sha(codec/"strata_web.wasm")=="1c04be667180dd9c9c99169aae6cf8790459f54ba4c3a712a999924e6152bcc6"
assert sha(codec/"development.mjs")=="08d9a541ad4afd12368b499c3f911131b9040c3f89ddd284da22dd4b54a662c5"
render=site/"render"
for n in ["renderer.js","records.mjs","scene-loader.mjs","road-surface.mjs","actual-city-test.mjs"]:shutil.copyfile(src/n,render/n)
shutil.copyfile(codec/"development.mjs",render/"development.mjs");shutil.copyfile(wasm,render/"strata_a02.wasm")
dest=render/"qa-city";dest.mkdir()
shutil.copyfile(codec/"strata_web.wasm",dest/"a01.wasm");shutil.copyfile(city/"context/context.bin",dest/"context.bin")
shutil.copyfile(city/"source-manifest.bin",dest/"source.bin");shutil.copyfile(city/"road-surface.json",dest/"roads.json")
roads=json.loads((dest/"roads.json").read_text());road_digest=sha(dest/"roads.json");counts=collections.Counter(f["tile_hash"] for f in roads["faces"])
tiles={};tile_by_hash={}
for side in ("west","east"):
 raw=(actual/"terrain"/f"{side}-0.bin").read_bytes()
 for i,r in enumerate(csv.DictReader((actual/"terrain"/f"{side}-0.csv").open())):
  x,z=int(r["cx"]),int(r["cz"]);data=raw[i*1057:(i+1)*1057]
  assert rawsha(b"STRATA/record/C1\0"+struct.pack("<H",10)+data)==r["hash"]
  tiles[x,z]=(r["hash"],data);tile_by_hash[r["hash"]]=(x,z)
assert set(counts)<=set(tile_by_hash)
mc=json.loads((mat/"city/city-materials.json").read_text())
assert mc["source_city_sha256"]!=d["source_city_sha256"] and not mc["bindings"]
profiles={p["parcel"]:p for p in mc["profiles"]}
base=json.loads((render/"scene.json").read_text())
atlas={**base["atlas"],"scope":"terrain-v1","sourceHashes":[],"terrainWorldId":world,"canonicalWorld":False,"worldId":ctx,"provenanceSha256":sha(render/"scene.json"),"qaTestOnly":True}
atlas.pop("sourceHash",None)
buildings={};expected={}
for row in tsv(city/"buildings.tsv"):
 parcel=row["parcel"];a=city/"buildings"/parcel;out=dest/parcel;out.mkdir()
 plan=(a/"plan.dev").read_bytes()
 assert rawsha(b"STRATA/record/DEV-CITY-v1\0"+struct.pack("<H",4)+plan)==row["source_hash"]
 shutil.copyfile(a/"plan.dev",out/"plan.dev")
 profile=profiles[parcel]
 assert (profile["building"],profile["history"],profile["build_event"])==(row["source_building"],row["state_event"],row["construction"])
 for n in ["albedo.rgba","roughness.r8"]:shutil.copyfile(mat/"city/lots"/parcel/n,out/n)
 assert sha(out/"albedo.rgba")==profile["albedo_sha256"] and sha(out/"roughness.r8")==profile["roughness_sha256"]
 page=dict(worldId=ctx,canonicalWorld=False,scope="district-v1",sourceHashes=[row["source_hash"]],row=2,albedo=f"qa-city/{parcel}/albedo.rgba",roughness=f"qa-city/{parcel}/roughness.r8",albedoSha256=sha(out/"albedo.rgba"),roughnessSha256=sha(out/"roughness.r8"),qaTestOnly=True,sourceCitySha256=mc["source_city_sha256"])
 meshes=[]
 for m in tsv(a/"meshes.tsv"):
  record=(a/m["record"]).read_bytes();gpu=(a/m["gpu"]).read_bytes()
  assert rawsha(b"STRATA/record/DEV-CITY-v1\0"+struct.pack("<H",6)+record)==m["hash"] and rawsha(gpu)==m["gpu_sha256"] and len(gpu)==28*int(m["indices"])
  assert record[50:82].hex()==row["source_hash"]
  shutil.copyfile(a/m["record"],out/m["record"])
  entry=dict(kind=6,schema=2,path=f"qa-city/{parcel}/{m['record']}",sourceHash=row["source_hash"],meshHash=m["hash"],part=m["part"],source=dict(kind=4,schema=2,path=f"qa-city/{parcel}/plan.dev"))
  meshes.append(entry)
  expected[m["hash"]]=dict(meshHash=m["hash"],sourceHash=row["source_hash"],part=m["part"],chunk=[m["cx"],m["cz"]],origin=[str(x) for x in struct.unpack_from("<qqq",record,82)],count=int(m["indices"]),sha256=m["gpu_sha256"],materials={str(int(k)):v for k,v in collections.Counter(struct.unpack_from("<f",gpu,i)[0] for i in range(24,len(gpu),28)).items()})
 buildings[parcel]=(meshes,page)
assert len(buildings)==63 and len(expected)==126
index={tuple(map(int,k.split(","))):v for k,v in json.loads((city/"chunk-index.json").read_text()).items()}
assert set(p for v in index.values() for p in v)==set(buildings)
centers=sorted(index)
covered=set(q for x,z in centers for q in [(x+dx,z+dz) for dx in [-1,0,1] for dz in [-1,0,1]])
for q in sorted(set(tile_by_hash[h] for h in counts)-covered):
 if q not in covered:centers.append(q);covered.update((q[0]+dx,q[1]+dz) for dx in [-1,0,1] for dz in [-1,0,1])
# Complete 3x3 near-set stress window additionally exercises worst observed closure.
specs=[(x,z,False) for x,z in centers]+[(-36,22,True)]
windows=[]
for k,(x,z,all_near) in enumerate(specs):
 window={(x+dx,z+dz) for dx in [-1,0,1] for dz in [-1,0,1]}
 near=window if all_near else {(x,z)}
 near_plans=set(p for q in near for p in index.get(q,[]))
 plans=sorted(set(p for q in window for p in index.get(q,[])))
 records=[];pages=[];checks=[]
 for parcel in plans:
  meshes,page=buildings[parcel];pages.append(page)
  for m in meshes:
   if m["part"]=="interior" and parcel not in near_plans:continue
   records.append({**m,"near":parcel in near_plans});checks.append(expected[m["meshHash"]])
 road_counts={}
 for q in sorted(window):
  h,data=tiles[q];path=f"qa-city/tile-{q[0]}-{q[1]}.bin";(render/path).write_bytes(data)
  records.append(dict(kind=10,schema=1,path=path,sourceHash=h,near=q in near,renderLod=0 if q in near else 1))
  if h in counts:road_counts[h]=counts[h]
 # Camera is a diagnostic inspection at the actual center terrain height, not A07 gameplay.
 h0=struct.unpack_from("<121q",tiles[x,z][1],87)[60]
 scene=dict(schema="strata-a02-dev-city-scene-v1",worldId=ctx,manifest="qa-city/source.bin",development=dict(contextId=ctx,sourceWorldId=world,context="qa-city/context.bin",wasm="qa-city/a01.wasm"),records=records,atlas=atlas,materialPages=pages,roadSurface=dict(contextId=ctx,sourceWorldId=world,sha256=road_digest,path="qa-city/roads.json"),camera=dict(worldId=ctx,eyeCm=[x*10000+5000,h0+170,z*10000+5000],yawCd=9000,pitchCd=0),qaTestOnly=True,independentMeshes=checks,roadCounts=road_counts)
 # Preflight GPU payload bounds, never trim near geometry.
 mesh_bytes=sum(m["count"]*28 for m in checks)+9*600*28+sum(road_counts.values())*3*28
 assert len(records)+len(road_counts)<=96 and mesh_bytes<=12000000 and len(pages)<32,(x,z,mesh_bytes,len(records))
 name=f"qa-city-window-{k}.json";(render/name).write_text(json.dumps(scene))
 windows.append(dict(path=name,center=[x,z],fullNear=all_near,plans=len(plans),meshBytesUpper=mesh_bytes))
(render/"qa-city-windows.json").write_text(json.dumps(dict(contextId=ctx,sourceCitySha256=d["source_city_sha256"],oldMaterialCitySha256=mc["source_city_sha256"],qaOnly=True,windows=windows,meshHashes=sorted(expected),roadCounts=counts),indent=2))
b["acceptance"]="A02 actual geometry/road GPU QA only; old A06 page binding explicitly not release"
b["assets"]={p.relative_to(site).as_posix():sha(p) for p in site.rglob("*") if p.is_file() and p.name!="build.json"}
(site/"build.json").write_text(json.dumps(b,indent=2))
print(f"Verified 898 actual geometry receipts; {len(windows)} windows, all 126 independent meshes, {len(roads['faces'])} road faces, 63 source-profile identity joins; old material city digest explicitly rejected for production")
