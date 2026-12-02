"""Repackage the already accepted 092cc7ec city; never rebuild 004 or A05.
Only A10 integration files and exact transport/acoustic inputs change."""
import hashlib,json,pathlib,shutil,subprocess,sys,zipfile
from transport_pages import stage
# Python module filename is transport_pages.py.
P=pathlib.Path
here=P(__file__).parent
base,art,archive,renderer_src,architecture_src,network_src,bridge,out=map(P,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,ensure_ascii=False,indent=2)+"\n")
def load(p):return json.loads(p.read_bytes())
def patch(p,old,new):
    s=p.read_text();assert s.count(old)==1,(p,old[:100]);p.write_text(s.replace(old,new))
b=load(base/"build.json");assert b["commit"]=="092cc7ec852f0d2ed19b0b22f22dd51ddc409e7d" and b["actualBuildingPlans"]==63 and b["canonicalWorld"] is False
assert set(b["assets"])=={p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file() and p.name!="build.json"}
for k,h in b["assets"].items():assert sha(base/k)==h,k
assert sha(archive)=="732d42399ca21c7a7297b6dedbacc6f8c79c4f8f839785eb8b1cdca9c97f83c8"
out.mkdir(parents=True,exist_ok=False)
ab=load(art/"build.json")
assert ab["artRevision"]=="A06-dev-art-v5" and ab["contextId"]==b["contextId"] and ab["citySha256"]==b["citySha256"] and ab["baselineBuildSha256"]==sha(base/"build.json")
assert len(ab["assets"])==753
for k,h in ab["assets"].items():assert sha(art/k)==h,k
for k,h in b["assets"].items():
    if not (k.startswith("materials/") or k in ("scene.json","city-runtime.mjs","render/renderer.js")):assert ab["assets"][k]==h,k
shutil.copytree(base,out,dirs_exist_ok=True)
shutil.rmtree(out/"materials");shutil.copytree(art/"materials",out/"materials")
for n in ("renderer.js","records.mjs","horizon.mjs","camera.mjs","scene-loader.mjs","road-surface.mjs"):shutil.copyfile(renderer_src/n,out/"render"/n)
shutil.copyfile(renderer_src/"target/wasm32-unknown-unknown/release/strata_a02.wasm",out/"render/strata_a02.wasm")
shutil.copyfile(architecture_src/"architecture-assets.mjs",out/"architecture-assets.mjs")
with zipfile.ZipFile(archive) as z:
    names=z.namelist();assert len(names)==len(set(names))==11 and all(P(n).name==n for n in names)
    tmp=out.parent/"transport-verified";tmp.mkdir();z.extractall(tmp)
stage(tmp,out)
# Reuse A02's WebGL2 scene projection/upload/readback. A10 supplies a thin,
# separately named, noncanonical data adapter, not another renderer.
shutil.copyfile(here/"transport-projection.mjs",out/"render/transport-projection.mjs")
records=out/"render/records.mjs"
patch(records,"    if(spec.roadSurface){",'''    if(spec.transportPages){
        if(!codec||spec.roadSurface||!Array.isArray(spec.transportPages)||spec.transportPages.length>64)throw Error("Exclusive DEV transport pages");
        const {projectTransportPage}=await import("./transport-projection.mjs");
        const seenPages=new Set();
        for(const entry of spec.transportPages){
            const raw=bytes(entry.bytes,2_000_000);
            inputBytes+=raw.length;if(inputBytes>maxScene)throw Error("Transport input budget");
            if(entry.contextId!==manifest.contextId||entry.sourceWorldId!==manifest.terrainWorldId||!HEX.test(entry.citySha256)||!HEX.test(entry.sha256)||await sha(raw)!==entry.sha256||seenPages.has(entry.sha256))throw Error("Transport page receipt");
            seenPages.add(entry.sha256);
            const c=projectTransportPage(raw,terrainRecords,{contextId:entry.contextId,sourceWorld:entry.sourceWorldId,citySha256:entry.citySha256});
            if(chunks.length>=maxRanges||(floats+c.data.length)*4>maxScene)throw Error("Transport GPU budget");
            chunks.push({slot:chunks.length,first:floats/7,count:c.data.length/7,origin:c.origin,min:c.min,max:c.max,kind:"road",domain:"A03-transport-render-v1",sourceHash:entry.sha256,terrainHash:c.terrainHash,near:false,materialPage:0});
            parts.push(c.data);floats+=c.data.length;
        }
    }
    if(spec.roadSurface){''')
# Consume A06's actual verified v5 materials and full room/portal acoustic artifact.
acoustic=load(out/"materials/city-acoustics.json")
assert acoustic["schema"]=="strata-a06-dev-acoustics-v1" and acoustic["contextId"]==b["contextId"] and acoustic["sourceCitySha256"]==b["citySha256"]
assert sha(out/"materials/city-acoustics.json")=="f2c849a8853a789a5fa8a02c824e124ae6488e9b879ea657937cb1d33483bcf4"
assert len(acoustic["plans"])==63 and sum(len(p["rooms"]) for p in acoustic["plans"].values())==1747 and sum(len(p["portals"]) for p in acoustic["plans"].values())==1782
# A08 closed opt-in mode; no E1 module, no endpoint setting, no public default.
a08=out/"a08";a08.mkdir()
for name in ("client.js","codec.js"):shutil.copyfile(network_src/"web"/name,a08/name)
shutil.copyfile(network_src/"game-presence/presence.mjs",a08/"presence.mjs")
shutil.copyfile(bridge,a08/"a08-bridge.wasm")
# Reuse A08 local presence, only change explicit noncanonical presentation.
patch(a08/"presence.mjs",'if(!runtime.metadata().manifestVerified||runtime.metadata().world!==world)', 'if(runtime.metadata().canonicalWorld!==false||!runtime.metadata().manifestVerified||runtime.metadata().contextId!==world)')
patch(a08/"presence.mjs",'Эксперимент C1. При подключении локальные узлы и участники получают вашу позицию и сетевые адреса. Только этот компьютер. Заметки остаются локальными; E1 выключен.', 'Закрытый DEV-CITY-v1. Только локальные узлы; участники получают позицию и сетевые адреса. Заметки подписаны и остаются локальными. E1 выключен.')
patch(a08/"presence.mjs",'endpoints:["http://127.0.0.1:8081","http://127.0.0.1:8082"]','endpoints:["http://127.0.0.1:8081","http://127.0.0.1:8082"],iceServers:[]')
for n in ("city-source.mjs","city-runtime.mjs","district-stream.mjs","s1-app.mjs","city-exploration.mjs"):shutil.copyfile(here/n,out/n)
scene=load(art/"scene.json")
scene["transport"]={"indexSha256":sha(out/"transport/index.json"),"historySha256":sha(out/"transport/source/transport-history.json"),"artifact":15594041356}
scene["materials"]["acousticsSha256"]=sha(out/"materials/city-acoustics.json")
scene.pop("cityArt",None) # A06 shader patch awaits compatible A02 horizon review.
scene["horizon"]=True
scene["closedDevelopmentPresence"]=True
scene["releaseCandidate"]=True
from city_tour import make_tour
make_tour(out,tmp)
scene["tourSha256"]=sha(out/"city-tour.json")
dump(out/"scene.json",scene)
# Old surface is deliberately not included in the live package.
(out/"road-surface.json").unlink()
b["commit"]=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
b["baseArtifact"]=15595213517;b["transportArtifact"]=15594041356;b["materialArtifact"]=15608733154;b["artRevision"]="A06-dev-art-v5";b["network"]="offline";b["closedDevelopmentPresence"]={"default":False,"loopbackOnly":True,"E1":False,"replicated":0};b["acceptance"]="RC pending browser and long-duration acceptance"
b["sourceCommits"]["A10Base"]="092cc7ec852f0d2ed19b0b22f22dd51ddc409e7d"
b["sourceArtifacts"]["A04Transport"]=15594041356
b["sourceArtifacts"]["A06Art"]=15608733154
b["sourceCommits"].update(A02="b491562414cd4696a18fc6bf6072bee543a6eee3",A05AssetReader="1e8ba1031ef0d5b471fe7bbef9e510e2839c71fa",A06="10298bfd5e4075b07016db99206f9070182d1253",A08="1814d355598d458ae67105aa8ad0a9e65fb524cd")
b["assets"]={p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob("*")) if p.is_file() and p.name!="build.json"}
dump(out/"build.json",b)
print("Single RC package",len(b["assets"]),"verified assets; original city and plan bytes unchanged")
