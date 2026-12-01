"""Independent A06 continuation of approved 004. No genesis/geometry regeneration."""
import csv
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
PLAN = "5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1"
PARCEL = "4c05bcfe25fc2d96d9c7df8951ca3a93cdcf20c0ff5d036ebb276358325c54c7"
PHYSICS = "4ac9fbedb9dda0d44d030525a0b390267f3db0e2"
PINS = {
    "01": "f6e3785e0c19d67ff539d3f21e2144ff99407418",
    "02": "18a398a3ff513790b8057f233fba9f854c0cb143",
    "03": "dfecc6c43ab816c336d2f0ae506b355b4b5ae56d",
    "06": "b2a66d3d9bbfaa5b2dcc5c905de1a586220f5130",
}
ARCHIVES = {
    "genesis": (15547355137, 46757458056, "34c7bba68be0ccfedfe3e68196e56cb248d4782aff2a9709a28eacfa496ce1c6"),
    "building": (15550447795, 46767684477, "e79beed79dbd7f0f5860160147e725444d0030b35315b3565ea49290e097bf83"),
    "physics": (15551618915, 46770711414, "b05734ba2a207e42fcccf5bbffa46a4f14cf4ada993681d2f59a7ea2ab236c2e"),
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(p):
    return p.read_bytes()

def js(p):
    return json.loads(read(p))

def write(p, data):
    p.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def record(kind, data):
    require(data[:2] == b"\x01\0" and data[2:34].hex() == WORLD, "C1 world/version")
    return sha(b"STRATA/record/C1\0" + struct.pack("<H", kind) + data)

def files(root):
    return {p.relative_to(root).as_posix(): sha(read(p)) for p in root.rglob("*") if p.is_file()}

def extract(source, out, expected):
    require(sha(read(source)) == expected, "raw ZIP digest differs: " + str(source))
    with zipfile.ZipFile(source) as z:
        info = z.infolist()
        require(len(info) <= 1024 and sum(x.file_size for x in info) <= 256 * 1024**2, "ZIP budget")
        seen = set()
        for x in info:
            p = PurePosixPath(x.filename)
            require(not p.is_absolute() and ".." not in p.parts and "\\" not in x.filename
                    and x.filename not in seen and (x.external_attr >> 16) & 0o170000 != 0o120000,
                    "unsafe ZIP member")
            seen.add(x.filename)
        out.mkdir()
        z.extractall(out)

def receipt(root, known):
    expected = js(root/"hashes.json")
    actual = files(root)
    require(set(actual) == set(expected) | {"hashes.json"}, "receipt file set")
    differences = sorted(k for k,v in expected.items() if actual[k] != v)
    require(differences == known, "receipt mismatches: " + str(differences))
    return len(expected)

def prepare(archive_dir, work, evidence):
    work.mkdir(parents=True, exist_ok=False)
    evidence.mkdir(parents=True, exist_ok=True)
    for name,(id_,run,digest) in ARCHIVES.items():
        metadata = archive_dir/f"{id_}.json"
        if metadata.exists():
            m = js(metadata)
            require(m["id"] == id_ and m["workflow_run"]["id"] == run and m["digest"] == "sha256:"+digest
                    and not m["expired"], "artifact API identity")
        extract(archive_dir/f"{id_}.zip", work/name, digest)
    g,b,p = (work/x for x in ("genesis","building","physics"))
    require(receipt(g, ["pipeline.log"]) == 65 and receipt(b, []) == 220, "receipt count")
    for folder,count in (("genesis",6),("natural",12)):
        require(files(g/folder) == files(b/folder) and len(files(g/folder)) == count, "frozen upstream " + folder)
    manifest = read(g/"genesis/manifest.bin")
    require(len(manifest)==160 and sha(b"STRATA/world/C1\0"+manifest)==WORLD, "manifest identity")
    require(sha(read(g/"genesis/generator.txt"))==manifest[64:96].hex()
            and sha(read(g/"genesis/params.txt"))==manifest[96:128].hex(), "genesis commitments")
    for line in (g/"genesis/SHA256SUMS").read_text().splitlines():
        h,name=line.split("  ")
        require(PurePosixPath(name).name==name and sha(read(g/"genesis"/name))==h, "genesis receipt")
    require(read(b/"history/manifest.bin")==read(b/"terrain/manifest.bin")==read(b/"building/manifest.bin")==manifest, "producer manifest")
    approved=js(b/"A00-S1-FREEZE-PINS.json")
    require(approved["source_policy"]["approval_status"]=="approved"
            and approved["source_policy"]["approved_inventory_sha256"]==sha(read(b/"S1-FREEZE-SOURCES.tsv"))
            and approved["visual_review"]["approved"] and approved["visual_review"]["exposure"]==850, "approved source/exposure")
    require(all(approved["agents"][k]["sha"]==v for k,v in PINS.items()), "source pins")
    idx=js(b/"history/records.json")
    require(idx["selected_parcel"]==PARCEL and idx["world"]==WORLD, "selected parcel")
    query=read(b/"history/selected-terrain-query.bin")
    require(query==read(b/"selected-terrain-query.bin") and record(1,query)==idx["terrain_query_hash"], "selected query parity")
    require(record(4,read(b/"building/building.c1"))==PLAN, "building source")
    # ParcelPlan and HistoryGraph are decoded independently by actual A01 Rust bridge.
    meta=dict(line.split("=",1) for line in (b/"building/metadata.txt").read_text().splitlines() if "=" in line)
    require(meta["source_hash"]==PLAN and meta["parcel"]==PARCEL and meta["world"]==WORLD, "building metadata")
    catalog=js(b/"building/renderer-sources-native.json")
    require(read(b/"building/renderer-sources-native.json")==read(p/"native/renderer-sources-native.json"), "A05/A07 native catalog")
    tile_rows=list(csv.DictReader((b/"building/terrain-tiles.csv").read_text().splitlines()))
    require(len(tile_rows)==4, "exact tile count")
    tiles={}
    for row in tile_rows:
        name=row["record"]
        require(PurePosixPath(name).name==name, "tile path")
        cx,cz=int(row["chunk_x"]),int(row["chunk_z"])
        raw=read(b/"building"/name)
        require(record(10,raw)==row["source_hash"] and raw==read(b/f"history/tile-{cx}-{cz}-1.bin"), "A03/A04/A05 tile")
        tiles[f"{cx},{cz}"]=row["source_hash"]
    require(catalog==dict(worldId=WORLD,planHash=PLAN,tileHashes=tiles), "exact native catalog")
    require((p/"source.txt").read_text().strip()==PHYSICS, "A07 runtime pin")
    require(sha(read(p/"physics-site/strata_a07_controller.wasm"))=="06cd95de5264498c5f9e1c120ab83ad1bf3b056adc0de470ea5670539ab421fb", "physics wasm")
    trace=read(p/"native/a07-trace.csv")
    require(sha(trace)=="ead73585db0a3a57ef51b2a29de0b189a09f0819afabf7f1881e81625557fdee", "native trace digest")
    counts={"street":239,"entry":3,"stairs":26,"apartment":5,"return":271}
    status=(p/"native/route-status.txt").read_text().splitlines()
    require(len(status)==5 and all(any(line.startswith(f"{k}: PASS {v}/{v} ") for line in status) for k,v in counts.items()), "native route status")
    for mode in ("native","wasm","chromium"):
        require((p/f"{mode}-exit.txt").read_text().strip()=="0", "physics exit "+mode)
    for mode in ("wasm","chromium"):
        result=js(p/mode/"a07-s1-result.json")
        require(result["ok"] and result["reached"]==544 and result["worldId"]==WORLD
                and result["sourceHash"]==PLAN and set(result["tileHashes"])==set(tiles.values())
                and result["last"]["tick"]=="9328" and result["last"]["recoveries"]=="0"
                and result["last"]["droppedEvents"]=="0", "physics result "+mode)
    require(read(p/"wasm/a07-s1-route.csv")==read(p/"chromium/a07-s1-route.csv"), "browser route parity")
    require(sha(read(p/"wasm/a07-s1-route.csv"))=="ec1a7cec0d175ba07635200002af814dfec3b0b9b018704b337d6d0a829f18f1", "route digest")
    parity=js(p/"parity-cpu-diagnostic.json")
    require(parity["passed"] and parity["ticks"]==9328 and all(parity[k]==v for k,v in catalog.items()), "physics parity")
    route=work/"route"
    route.mkdir()
    for name in ("metadata.txt","renderer-sources-native.json"):
        shutil.copyfile(b/"building"/name,route/name)
    for name in ("a07-trace.csv","route-status.txt"):
        shutil.copyfile(p/"native"/name,route/name)
    write(evidence/"intake.json", dict(world=WORLD,planHash=PLAN,parcel=PARCEL,archives=ARCHIVES,
          sourcePins=PINS,physics=PHYSICS,sourceCatalog=catalog,routeTraceSha256=sha(trace),
          querySha256=sha(query),querySourceHash=idx["terrain_query_hash"],historyStrict="FAIL retained",
          originalBuildingRoute="FAIL retained; approved successor route PASS",genesisReceipt="64/65; known pipeline.log mismatch",
          buildingReceipt="220/220",routePoints=544,routeTicks=9328))
    print("actual 004 intake PASS; no generation")

def call(*args, env=None, cwd=None):
    print("+", *map(str,args), flush=True)
    subprocess.run(list(map(str,args)),check=True,env=env,cwd=cwd)

def export(work, evidence, root, a02, a03, a06):
    b=work/"building"
    g=work/"genesis/genesis"
    checkouts={"01":root,"02":a02,"03":a03,"06":a06}
    for owner,path in checkouts.items():
        require(subprocess.check_output(["git","-C",path,"rev-parse","HEAD"],text=True).strip()==PINS[owner], "checkout pin "+owner)
        require(not subprocess.check_output(["git","-C",path,"status","--porcelain","--untracked-files=no"],text=True).strip(), "dirty checkout "+owner)
    inventory=read(b/"S1-FREEZE-SOURCES.tsv")
    rows=list(csv.DictReader(io.StringIO(inventory.decode()),delimiter="\t"))
    verified={}
    for row in rows:
        owner=row["owner"]
        if owner in checkouts:
            require(row["origin_commit"]==PINS[owner], "inventory origin")
            raw=read(checkouts[owner]/row["path"])
            require(sha(raw)==row["sha256"], "pinned source hash "+row["path"])
            verified[row["path"]]=row["sha256"]
    require(read(root/"crates/strata-decay/src/algorithm.rs")==read(a06/"crates/strata-decay/src/algorithm.rs"),"single algorithm bytes")
    write(evidence/"source-verification.json",dict(pins=PINS,files=verified,inventorySha256=sha(inventory)))
    # Copy exact A03 adapter paths into disposable A01 checkout, not a production branch.
    dst=root/"experiments/agent-03"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(a03/"experiments/agent-03",dst)
    for row in rows:
        if row["owner"]=="03":
            require(sha(read(root/row["path"]))==row["sha256"],"copied A03 source")
    integ=a06/"experiments/agent-06/integration"
    env=dict(os.environ,RUSTUP_TOOLCHAIN="1.85.1")
    env.pop("CARGO_PROFILE_RELEASE_LTO",None)
    call("rustc","+1.85.1","-Vv",env=env)
    call("bash",integ/"build-seed.sh",root,work/"seed",env=env)
    call("bash",integ/"build-query.sh",root,work/"query",env=dict(env,CARGO_PROFILE_RELEASE_LTO="false"))
    h=b/"history"
    selected=evidence/"selected-query.bin"
    call(work/"query/selected-query",g/"manifest.bin",g/"generator.txt",g/"params.txt",h/"selected-parcel.bin",selected,env=env)
    require(read(selected)==read(h/"selected-terrain-query.bin")==read(b/"selected-terrain-query.bin"),"independent selected-query bytes")
    print("independent selected-query parity",sha(read(selected)),flush=True)
    idx=js(h/"records.json")
    doc=js(h/"history.json")
    parcel=next(p for p in doc["epochs"][-1]["parcels"] if p["id"]==idx["selected_parcel"])
    graph=h/next(x["file"] for x in idx["graphs"] if x["region"]==parcel["region"])
    tiles=[b/"building"/r["record"] for r in csv.DictReader((b/"building/terrain-tiles.csv").read_text().splitlines())]
    args=[h/"history.json",h/"handoff.json",b/"building/building.c1",selected,h/"selected-parcel.bin",graph,
          g/"manifest.bin",g/"generator.txt",g/"params.txt",work/"seed/visual-seed"]
    materials=evidence/"materials"
    call(sys.executable,integ/"build_package.py",*args,materials,"--exposure","850","--route-dir",work/"route","--tiles",*tiles,env=env)
    call(sys.executable,integ/"build_package.py",*args,work/"repeat","--exposure","850","--route-dir",work/"route","--tiles",*tiles,env=env)
    require(files(materials)==files(work/"repeat"),"non-deterministic material export")
    m=js(materials/"material-atlas.json")
    require(m["world"]==WORLD and m["source_hash"]==PLAN and m["parcel"]==PARCEL and m["visual_version"]==3,"atlas identity")
    for key,n in (("albedo",332928),("roughness",83232)):
        raw=read(materials/m[key]["path"])
        require(len(raw)==n and sha(raw)==m[key]["sha256"],"atlas digest "+key)
    require(sha(read(materials/"acoustics.json"))==m["acoustics"]["sha256"],"acoustic digest")
    write(evidence/"materials-receipt.json",dict(world=WORLD,planHash=PLAN,materialPin=PINS["06"],sourceCatalog=js(b/"building/renderer-sources-native.json"),
          querySha256=sha(read(selected)),repeatEqual=True,files=files(materials)))
    print("actual material export PASS",m["albedo"]["sha256"],m["roughness"]["sha256"],flush=True)

def renderer(work,evidence,a02,a06):
    b=work/"building"
    g=work/"genesis/genesis"
    integ=a06/"experiments/agent-06/integration"
    renderer=a02/"experiments/agent-02"
    call("node",renderer/"compat_test.mjs")
    call(sys.executable,"-m","unittest","discover","-s",integ,"-p","test_gpu_evidence.py","-v")
    call(sys.executable,renderer/"stage_s1.py",g/"manifest.bin",g/"generator.txt",g/"params.txt",b/"history/handoff.json",b/"terrain",b/"building",evidence/"materials",evidence/"renderer")
    call(sys.executable,integ/"stage_review.py",a02,evidence/"materials",evidence/"review", "--expected-sha",PINS["02"],"--a02-package",evidence/"renderer")
    import time
    import urllib.request
    with (evidence/"http.log").open("w") as log:
        proc=subprocess.Popen([sys.executable,"-m","http.server","8086","--bind","127.0.0.1","--directory",str(evidence/"review")],stdout=log,stderr=log)
        try:
            for _ in range(50):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8086/",timeout=1) as resp:
                        if resp.status==200: break
                except OSError:
                    time.sleep(.1)
            else: raise RuntimeError("HTTP server unavailable")
            call(sys.executable,integ/"capture_a02.py","http://127.0.0.1:8086/",evidence/"review",evidence/"screens")
        finally:
            proc.terminate()
            proc.wait()
    print("actual GPU comparison PASS; manual legibility pending")

if __name__=="__main__":
    mode,*argv=sys.argv[1:]
    paths=list(map(lambda p:Path(p).resolve(),argv))
    if mode=="prepare":
        prepare(*paths)
    elif mode=="export":
        export(*paths)
    elif mode=="renderer":
        renderer(*paths)
    else:
        raise ValueError("unknown mode")
