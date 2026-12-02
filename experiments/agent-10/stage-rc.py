"""Repackage the already accepted 092cc7ec city; never rebuild 004 or A05.
Only A10 integration files and exact transport/acoustic inputs change."""
import hashlib,json,pathlib,shutil,subprocess,sys,zipfile
from transport_pages import stage
# Python module filename is transport_pages.py.
P=pathlib.Path
here=P(__file__).parent
base,archive,material_src,out=map(P,sys.argv[1:])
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
shutil.copytree(base,out,dirs_exist_ok=True)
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
# Existing A06 room/acoustic tuning is called on exact A01-decoded DEV rooms.
# c1_gallery imports are heavy; import the pinned module with its exact id_text.
import importlib.util
sys.path.insert(0,str(material_src))
spec=importlib.util.spec_from_file_location("a06_acoustics",material_src/"integration/acoustics.py")
a06=importlib.util.module_from_spec(spec);spec.loader.exec_module(a06)
catalog=load(out/"city-catalog.json");profiles={p["parcel"]:p for p in load(out/"materials/city-materials.json")["profiles"]}
acoustic={}
for parcel,p in sorted(catalog["plans"].items()):
    rooms=a06.room_metadata(sorted([{"id":r["id"],"bounds_cm":r["min"]+r["max"]} for r in p["rooms"]],key=lambda r:r["id"]))
    acoustic[p["sourceHash"]]={"parcel":parcel,"rooms":rooms,"environment":profiles[parcel]["environment"],"sourceBuilding":p["sourceBuilding"]}
assert len(acoustic)==63 and sum(len(p["rooms"]) for p in acoustic.values())==1747
dump(out/"materials/city-acoustics.json",{"schema":"strata-a10-a06-city-acoustics-v1","canonicalWorld":False,"contextId":b["contextId"],"sourceCitySha256":b["citySha256"],"sourceAcousticsSha256":sha(material_src/"integration/acoustics.py"),"materials":a06.MATERIALS,"plans":acoustic,"policy":"A06 empty-hard-surface artistic hints; no measured acoustics; no powered machinery"})
for n in ("city-source.mjs","city-runtime.mjs","district-stream.mjs","s1-app.mjs","city-exploration.mjs"):shutil.copyfile(here/n,out/n)
scene=load(out/"scene.json")
scene["transport"]={"indexSha256":sha(out/"transport/index.json"),"historySha256":sha(out/"transport/source/transport-history.json"),"artifact":15594041356}
scene["materials"]["acousticsSha256"]=sha(out/"materials/city-acoustics.json")
scene["releaseCandidate"]=True
dump(out/"scene.json",scene)
# Old surface is deliberately not included in the live package.
(out/"road-surface.json").unlink()
b["commit"]=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
b["baseArtifact"]=15595213517;b["transportArtifact"]=15594041356;b["acceptance"]="RC pending browser and long-duration acceptance"
b["sourceCommits"]["A10Base"]="092cc7ec852f0d2ed19b0b22f22dd51ddc409e7d"
b["sourceArtifacts"]["A04Transport"]=15594041356
b["assets"]={p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob("*")) if p.is_file() and p.name!="build.json"}
dump(out/"build.json",b)
print("Single RC package",len(b["assets"]),"verified assets; original city and plan bytes unchanged")
