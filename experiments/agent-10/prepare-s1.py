"""Build the A10 presentation bundle from actual A01–A07 artifacts.
No fixture fallback, generators, record codec, renderer or physics here."""
import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import struct
from collections import deque
from pathlib import Path
from s1_provenance import require_exact_terrain

HERE = Path(__file__).resolve().parent
ZERO = "0"*64

def need(ok, message):
    if not ok:
        raise ValueError(message)

def read(path, limit=64*1024*1024):
    need(path.is_file() and path.stat().st_size <= limit, f"missing/oversized {path}")
    return path.read_bytes()

def document(path):
    return json.loads(read(path))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def point(p):
    need(isinstance(p,list) and len(p)==3 and all(type(v) is int and abs(v)<=10**12 for v in p), "invalid cm point")
    return p

def contains(room, p):
    return all(a <= v < b for a,b,v in zip(room["min"],room["max"],p))

def dedup(points):
    out=[]
    for p in points:
        if not out or out[-1]!=p:
            out.append(p)
    return out

def route_metadata(physics, handoff, route_csv, handoff_route):
    plan=physics["plan"]
    origin=plan["origin"]
    approach=[point(p) for p in handoff["approach"]]
    need(len(approach)>=2, "missing A04 approach")
    local=[[v-o for v,o in zip(p,origin)] for p in approach]
    rows=list(csv.DictReader(route_csv.splitlines()))
    inbound=[[int(row[k+"_cm"]) for k in "xyz"] for row in rows if row["phase"] in ("street","entry","stairs","apartment")]
    outbound=[[int(row[k+"_cm"]) for k in "xyz"] for row in rows if row["phase"]=="return"]
    checkpoints=document(handoff_route)
    expected=[dict(phase=row["phase"], feet=[int(row[k+"_cm"])+o for k,o in zip("xyz",origin)],
                   strict=(i+1==len(rows) or rows[i+1]["phase"]!=row["phase"]))
              for i,row in enumerate(rows) if row["phase"] in ("street","entry","stairs","apartment","return")]
    need(checkpoints==expected,"A05 route.json differs from route-plan.csv")
    need(len(inbound)>len(local) and inbound[:len(local)]==local and len(outbound)>1 and outbound[-len(local):]==list(reversed(local)), "A05 route/road mismatch")
    target=[room for room in plan["rooms"] if contains(room,inbound[-1])]
    need(len(target)==1,"A05 apartment endpoint is not in exactly one canonical room")
    target=target[0]["id"]
    # Recover the graph edges used by A05's exported route, then compare every waypoint.
    # This is presentation metadata validation, not a pathfinder used to drive gameplay.
    prev={ZERO:None}
    queue=deque([ZERO])
    while queue and target not in prev:
        node=queue.popleft()
        for portal in plan["portals"]:
            if portal["blocked"]:
                continue
            if portal["from"]==node:
                nxt,forward=portal["to"],True
            elif portal["to"]==node:
                nxt,forward=portal["from"],False
            else:
                continue
            if nxt not in prev:
                prev[nxt]=(node,portal,forward)
                queue.append(nxt)
    need(target in prev,"A05 apartment unreachable in canonical graph")
    edges=[]
    node=target
    while node!=ZERO:
        parent,portal,forward=prev[node]
        edges.append(dict(id=portal["id"],fromRoom=parent,toRoom=node,kind=portal["kind"],points=portal["waypoints"] if forward else list(reversed(portal["waypoints"]))))
        node=parent
    edges.reverse()
    need(len(edges)>=3 and dedup([p for e in edges for p in e["points"]])==dedup(inbound[len(local):]),"A05 exported route does not match canonical portal path")
    need(dedup([p for e in reversed(edges) for p in reversed(e["points"])])==dedup(outbound[:-len(local)]),"A05 return route does not match canonical portal path")
    stairs=[e for e in edges if e["kind"]==2 and e["points"][-1][1]>e["points"][0][1]]
    need(stairs and edges[0]["id"]!=stairs[0]["id"] and stairs[0]["id"]!=edges[-1]["id"],"A05 route missing real stair/room")
    return dict(entryPortal=edges[0]["id"],stairPortal=stairs[0]["id"],roomPortal=edges[-1]["id"],room=target,
                spawnFeet=approach[0],edges=edges,road=approach,checkpoints=checkpoints)

def prepare(args):
    a02=args.render.resolve()
    rm=document(a02/"scene.json")
    need(rm["schema"]=="strata-a02-s1-scene-v1","A02 package schema")
    report=document(a02/"build.json")
    required_files={"renderer.js","records.mjs","scene-loader.mjs","camera.mjs","strata_a02.wasm","scene.json",
                    rm["manifest"],rm["atlas"]["albedo"],rm["atlas"]["roughness"],*(e["path"] for e in rm["records"])}
    need(required_files<=report["files"].keys(),"A02 package receipt missing a consumed asset")
    for p,h in report["files"].items():
        f=(a02/p).resolve()
        need(f.is_relative_to(a02) and f==a02/p and sha(read(f))==h,"A02 package digest mismatch")
    manifest=read(args.manifest,160)
    need(read(a02/rm["manifest"],160)==manifest,"A02 manifest mismatch")
    tiles=[e for e in rm["records"] if e["kind"]==10]
    plans=[e for e in rm["records"] if e["kind"]==4]
    need(len(plans)==1 and 1<=len(tiles)<=63 and len(rm["records"])==len(tiles)+1,"A02 source catalog shape")
    b=args.building.resolve()
    need(read(a02/plans[0]["path"])==read(b/"building.c1"),"A02/A05 actual plan bytes differ")
    paths=[str((a02/e["path"]).resolve()) for e in tiles]
    need(all(Path(p).is_relative_to(a02) for p in paths),"unsafe A02 tile path")
    projection=json.loads(subprocess.check_output([str(args.projector.resolve()),str(args.manifest.resolve()),str(args.generator.resolve()),str(args.parameters.resolve()),str(b/"building.c1"),str(b/"colliders.c1pack"),str(args.parcel.resolve()),str(args.history_record.resolve()),*(['--history-extra',str(args.history_extra.resolve())] if args.history_extra else []),*paths],text=True))
    world=projection["worldId"]
    plan_hash=projection["plan"]["sourceHash"]
    need(world==rm["worldId"] and plan_hash==plans[0]["sourceHash"],"A01/A02 source mismatch")
    need(sorted(t["sourceHash"] for t in projection["tiles"])==sorted(t["sourceHash"] for t in tiles),"A01/A02 tile mismatch")
    # A01's external official manifest artifact, never A09's diagnostic genesis.
    genesis=args.manifest.resolve().parent
    receipt=document(genesis/"build.json")
    need(manifest[16:32]==b"STRATA-S1-DEV001" and receipt["stage"]=="s1-dev-candidate" and receipt["world_id"]==world and
         receipt["generator_digest"]==sha(read(args.generator)) and receipt["parameter_digest"]==sha(read(args.parameters)) and
         read(genesis/"world-id.txt")==bytes(world+"\n","ascii"),"A01 official genesis receipt mismatch")
    checks={name:sha(read(genesis/name)) for name in ("build.json","generator.txt","manifest.bin","params.txt","world-id.txt")}
    need((genesis/"SHA256SUMS").read_text()=="".join(h+"  "+name+"\n" for name,h in checks.items()),"A01 genesis checksum list mismatch")
    need(read(genesis/"generator.txt")==read(args.generator) and read(genesis/"params.txt")==read(args.parameters),"A01 external commitment bytes mismatch")
    history=document(args.history)
    handoff=document(args.handoff)
    need(history["schema"]=="a04-s1-v2" and history["world"]==world and history["manifest"]==manifest.hex() and handoff["world"]==world and handoff["manifest"]==manifest.hex() and handoff["parcel"]==projection["parcel"] and handoff["history"]==projection["history"],"A04 canonical handoff mismatch")
    by_id={e["id"]:e for e in history["events"]}
    need(len(by_id)==len(history["events"]),"duplicate A04 event")
    canonical_events=projection.pop("canonicalEvents")
    for event in canonical_events:
        need(event["id"] in by_id and all(by_id[event["id"]].get(k)==v for k,v in event.items()),"A04 JSON differs from A01-decoded HistoryGraph")
    # Only A01-decoded event records may be displayed as historical evidence.
    canonical_ids={e["id"] for e in canonical_events}
    need(projection["history"] in canonical_ids,"missing selected canonical history")
    # Adjacent regional graphs may contain identical shared predecessor events.
    # Each was independently decoded; allow only byte-equivalent projected fields.
    unique={}
    for event in canonical_events:
        need(event["id"] not in unique or unique[event["id"]]==event,"conflicting canonical history event copies")
        unique[event["id"]]=event
    if args.history_extra:
        need(canonical_ids==set(by_id),"actual regional HistoryGraph coverage mismatch")
    history["events"]=[e for e in history["events"] if e["id"] in canonical_ids]
    meta=document(args.materials/"material-atlas.json")
    acoustic=document(args.materials/"acoustics.json")
    need(meta["world"]==world and meta["building"]==projection["building"] and meta["source_hash"]==plan_hash and meta["history"]==projection["history"] and meta["parcel"]==projection["parcel"] and meta["history_source"]==projection["historyGraphHash"],"A06 source/lineage mismatch")
    need(meta["albedo"]["sha256"]==rm["atlas"]["albedoSha256"] and meta["roughness"]["sha256"]==rm["atlas"]["roughnessSha256"],"A06/A02 atlas mismatch")
    need(acoustic["world"]==world and acoustic["building"]==projection["building"] and acoustic["source_hash"]==plan_hash and meta["acoustics"]["sha256"]==sha(read(args.materials/"acoustics.json")),"A06 acoustics mismatch")
    route=route_metadata(projection,handoff,(b/"route-plan.csv").read_text(),b/"route.json")
    projection["spawn"]=route["spawnFeet"]
    native=document(b/"physics-scene.json")
    for k in ("worldId","origin","horizontalLimit","verticalLimit","finalEpoch","spawn","colliders"):
        need(native[k]==projection[k],"A05 native physics projection mismatch: "+k)
    for k in ("worldId","sourceHash","origin","components","portals"):
        need(native["plan"][k]==projection["plan"][k],"A05 native plan mismatch: "+k)
    catalog=require_exact_terrain(projection,native,document(b/"renderer-sources-native.json"),handoff)
    # Independently hash actual A05 native GPU material streams, not A02 declarations.
    expected=[]
    seen=set()
    for row in csv.DictReader((b/"mesh-batches.csv").read_text().splitlines()):
        kind={"building":4,"terrain":10}[row["kind"]]
        key=(kind,int(row["chunk_x"]),int(row["chunk_z"]))
        need(key not in seen and len(seen)<64,"duplicate/oversized native mesh catalog")
        seen.add(key)
        name=row["gpu_material"]
        need(Path(name).name==name,"unsafe A05 stream path")
        raw=read(b/name,8_000_000)
        count=int(row["indices"])
        need(count>0 and count%3==0 and len(raw)==count*28,"A05 GPU stream shape")
        source=row["source_hash"]
        need(source==(plan_hash if kind==4 else catalog.get(f"{key[1]},{key[2]}")),"A05 GPU stream source")
        materials={}
        for i in range(24,len(raw),28):
            v=struct.unpack_from("<f",raw,i)[0]
            need(v in (1,2,3,4,5,6),"A05 GPU material")
            k=str(int(v)); materials[k]=materials.get(k,0)+1
        expected.append(dict(kind=kind,sourceHash=source,origin=[row["origin_"+k] for k in "xyz"],count=count,sha256=sha(raw),materials=materials))
    def batch_key(e):
        return (e["kind"],e["sourceHash"],tuple(e["origin"]),e["count"],e["sha256"])
    need(expected and sorted(map(batch_key,expected))==sorted(map(batch_key,rm["expectedBatches"])),"A05/A02 independent GPU batch metadata mismatch")
    need({f"{x},{z}" for k,x,z in seen if k==10}==set(catalog) and any(k==4 for k,_,_ in seen),"incomplete A05 GPU streams")
    sources=sorted(catalog.values())
    side=dict(world=world,planHash=plan_hash,terrainHashes=sources)
    scene=dict(stage="s1-offline",world=world,manifestVerified=True,planHash=plan_hash,parcel=projection["parcel"],history=projection["history"],building=projection["building"],render=side,physics=side,
               materials=dict(world=world,planHash=plan_hash,atlasHash=meta["albedo"]["sha256"]),route=route)
    producers=document(args.producers)
    for k in ("A01","A02","A03","A04","A05","A06","A07"):
        need(isinstance(producers.get(k),str) and len(producers[k])==40 and all(c in "0123456789abcdef" for c in producers[k]),"missing immutable producer SHA "+k)
    out=args.out.resolve()
    out.mkdir()
    (out/"render").mkdir()
    # Copy only A02's runtime/record loader and exact data, not its trace demo.
    for p in ["renderer.js","records.mjs","scene-loader.mjs","camera.mjs","strata_a02.wasm","scene.json"]:
        shutil.copyfile(a02/p,out/"render"/p)
    for e in rm["records"]:
        p=e["path"]
        need(p.startswith("data/") and (a02/p).resolve().is_relative_to(a02),"invalid record path")
    for p in [rm["manifest"],rm["atlas"]["albedo"],rm["atlas"]["roughness"],*(e["path"] for e in rm["records"])]:
        src=(a02/p).resolve()
        need(src.is_relative_to(a02) and p.startswith("data/"),"invalid A02 data path")
        dest=out/"render"/p
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
    (out/"physics").mkdir()
    shutil.copyfile(args.physics_module,out/"physics"/"scene.mjs")
    need(read(args.physics_wasm)[:4]==b"\0asm","not actual A07 WASM")
    shutil.copyfile(args.physics_wasm,out/"physics"/"strata_a07_controller.wasm")
    for src,dst in [(args.manifest,"manifest.bin"),(args.generator,"generator.txt"),(args.parameters,"params.txt"),(args.materials/"acoustics.json","acoustics.json"),(HERE/"runtime.mjs","runtime.mjs"),(HERE/"s1-route-tracker.mjs","s1-route-tracker.mjs")]:
        shutil.copyfile(src,out/dst)
    (out/"genesis.json").write_text(json.dumps(receipt))
    (out/"gpu-expected.json").write_text(json.dumps(expected))
    shutil.copyfile(HERE/"s1-gpu-audit.mjs",out/"s1-gpu-audit.mjs")
    (out/"history.json").write_text(json.dumps(history,ensure_ascii=False))
    (out/"scene.json").write_text(json.dumps(scene,ensure_ascii=False,indent=2))
    (out/"physics.json").write_text(json.dumps(projection,ensure_ascii=False))
    files={p.relative_to(out).as_posix():sha(read(p)) for p in sorted(out.rglob("*")) if p.is_file()}
    (out/"bundle.json").write_text(json.dumps(dict(stage="s1-offline-candidate",world=world,producers=producers,files=files,sourceCatalog=catalog),indent=2))
    print("A10 staged matching producer data; browser route still required:",out)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","generator","parameters","render","building","parcel","history_record","history","handoff","materials","projector","physics_module","physics_wasm","producers","out"):
        p.add_argument(name,type=Path)
    p.add_argument("--history-extra",type=Path,help="second actual regional C1 graph for cross-region predecessors")
    prepare(p.parse_args())
