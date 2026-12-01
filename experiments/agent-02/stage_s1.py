"""Stage actual producer artifacts for A02/A10; no synthetic fallback."""
import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMIT = 8_000_000


def digest(b):
    return hashlib.sha256(b).hexdigest()


def domain(name, b):
    return digest(name.encode("ascii") + b"\0" + b)


def read(path, limit=LIMIT):
    if path.stat().st_size > limit:
        raise ValueError(f"oversized file: {path}")
    return path.read_bytes()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify_record(b, kind, world, expected):
    require(b[:2] == b"\x01\0" and b[2:34].hex() == world, "record world/version")
    require(domain("STRATA/record/C1", struct.pack("<H", kind) + b) == expected, "source_hash")


def terrain_index(root, world, epoch):
    tiles = {}
    for region in ("west", "east"):
        b = read(root / f"{region}-1.bin")
        with (root / f"{region}-1.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        require(len(rows) == 1600 and len(b) == len(rows) * 1057, "A03 record count")
        for i, row in enumerate(rows):
            key = (int(row["cx"]), int(row["cz"]))
            record = b[i * 1057:(i + 1) * 1057]
            verify_record(record, 10, world, row["hash"])
            require(struct.unpack_from("<qqIB", record, 34) == (*key, epoch, 1), "terrain chunk/layer/epoch")
            require(struct.unpack_from("<qqqII", record, 55) == (key[0]*10000, 0, key[1]*10000, 1000, 121), "terrain grid")
            require(key not in tiles, "duplicate terrain")
            heights = struct.unpack_from("<121q", record, 87)
            tiles[key] = (record, row["hash"], heights)
    return tiles


def check_seams(keys, tiles):
    for x, z in keys:
        a = tiles[x, z][2]
        if (x + 1, z) in keys:
            b = tiles[x + 1, z][2]
            require(all(a[i*11+10] == b[i*11] for i in range(11)), "x seam mismatch")
        if (x, z + 1) in keys:
            b = tiles[x, z + 1][2]
            require(a[110:] == b[:11], "z seam mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "generator", "parameters", "handoff", "terrain", "building", "materials", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--wasm", type=Path, help="already built exact A02 WASM in staged CI")
    args = parser.parse_args()
    manifest = read(args.manifest, 160)
    require(len(manifest) == 160 and manifest[:8] == b"STRATAC1", "manifest length/magic")
    require(digest(read(args.generator)) == manifest[64:96].hex(), "generator commitment mismatch")
    require(digest(read(args.parameters)) == manifest[96:128].hex(), "parameter commitment mismatch")
    world = domain("STRATA/world/C1", manifest)
    epoch = struct.unpack_from("<I", manifest, 152)[0]
    handoff = json.loads(read(args.handoff))
    require(handoff["world"] == world and handoff["manifest"] == manifest.hex(), "A04 world/manifest")
    require(read(args.terrain/"manifest.bin",160) == manifest, "A03 manifest")
    building = read(args.building/"building.c1")
    meta = dict(line.split("=", 1) for line in (args.building/"metadata.txt").read_text().splitlines() if "=" in line)
    source = meta["source_hash"]
    verify_record(building, 4, world, source)
    require(building[34:66].hex() == meta["building"], "building ID")
    require(building[66:98].hex() == handoff["parcel"] and building[98:130].hex() == handoff["history"], "A04/A05 lineage")
    origin = struct.unpack_from("<qqq", building, 130)
    with (args.building/"colliders-c1.csv").open(newline="") as f:
        colliders = list(csv.DictReader(f))
    require(colliders and all(c["source_hash"] == source and tuple(int(c["origin_"+k]) for k in "xyz") == origin for c in colliders), "A05/A07 collider source/origin")
    mat = json.loads(read(args.materials/"material-atlas.json"))
    require(mat["schema"] == "strata-a06-atlas-v1" and mat["world"] == world and mat["source_hash"] == source, "A06 world/building source")
    require(mat["parcel"] == handoff["parcel"] and mat["history"] == handoff["history"] and mat["building"] == meta["building"], "A06 lineage")
    require(tuple(mat[k] for k in ("width","height","tile","gutter","stride","repeat_cm")) == (408,204,64,2,68,100), "A06 atlas layout")
    albedo = read(args.materials/"albedo.rgba",332928)
    roughness = read(args.materials/"roughness.r8",83232)
    require(len(albedo) == 332928 and len(roughness) == 83232, "A06 atlas length")
    require(digest(albedo) == mat["albedo"]["sha256"] and digest(roughness) == mat["roughness"]["sha256"], "A06 atlas hashes")
    tiles = terrain_index(args.terrain, world, epoch)
    mandatory = set()
    for tile in handoff["engineered_tiles"]:
        key = tuple(tile["chunk"])
        require(key in tiles and tuple(tile["surface"]) == tiles[key][2], "A03/A04 engineered sample mismatch")
        mandatory.add(key)
    require(mandatory, "no A04 engineered tiles")
    approach = handoff["approach"]
    entry = handoff["entrance"]
    require(len(approach) >= 2 and approach[-1][0::2] == entry[0::2]
            and abs(approach[-1][1] - entry[1]) <= 5, "missing real entrance approach")
    mandatory.update((q[0]//10000, q[2]//10000) for q in approach)
    # A05/A07 own the exact selected collision set. Never expand the
    # renderer neighborhood independently of the physical scene.
    with (args.building/"terrain-tiles.csv").open(newline="") as f:
        selected = list(csv.DictReader(f))
    require(0 < len(selected) <= 48, "A05 tile count")
    keys = set()
    tile_hashes = {}
    for row in selected:
        key = (int(row["chunk_x"]), int(row["chunk_z"]))
        name = row["record"]
        require(Path(name).name == name and key in tiles and key not in keys,
                "invalid A05 terrain record path/chunk")
        raw, h, _ = tiles[key]
        require(h == row["source_hash"] and read(args.building/name,1057) == raw,
                "A03/A05 terrain bytes or hash differ")
        keys.add(key)
        tile_hashes[f"{key[0]},{key[1]}"] = h
    require(mandatory <= keys, "A05 physics lacks required approach/parcel tiles")
    phys = json.loads(read(args.building/"physics-scene.json"))
    require(phys["worldId"] == world and phys["plan"]["sourceHash"] == source
            and tuple(phys["origin"]) == origin, "A07 plan/world/origin")
    actual = {}
    for t in phys["tiles"]:
        key = tuple(t["chunk"])
        require(key in keys and key not in actual and t["worldId"] == world,
                "A07 tile set")
        raw,h,heights = tiles[key]
        require(t["sourceHash"] == h and tuple(t["heights"]) == heights
                and t["origin"] == [key[0]*10000,0,key[1]*10000]
                and t["epoch"] == epoch and t["layer"] == 1
                and t["stepCm"] == 1000 and t["material"] == struct.unpack_from("<H",raw,1055)[0],
                "A07 terrain fields differ")
        actual[key] = h
    require(set(actual) == keys, "A07/A05 terrain set differs")
    native = json.loads(read(args.building/"renderer-sources-native.json"))
    require(native == dict(worldId=world,planHash=source,tileHashes=tile_hashes),
            "A05 native source catalog mismatch")
    expected = []
    seen_batches = set()
    seen_terrain = set()
    with (args.building/"mesh-batches.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            kind = row["kind"]
            key = (int(row["chunk_x"]),int(row["chunk_z"]))
            require(kind in ("building","terrain") and (kind,key) not in seen_batches,
                    "invalid or duplicate A05 mesh range")
            seen_batches.add((kind,key))
            require(len(seen_batches) <= 64, "mesh range budget")
            expected_source = source if kind == "building" else tiles[key][1]
            require(row["source_hash"] == expected_source, "A05 mesh source")
            if kind == "terrain":
                require(key in keys, "unexpected A05 terrain batch")
                seen_terrain.add(key)
            record, gpu = row["record"], row["gpu_material"]
            require(Path(record).name == record and Path(gpu).name == gpu, "mesh path")
            raw = read(args.building/record)
            verify_record(raw,6,world,row["mesh_hash"])
            require(raw[50:82].hex() == expected_source, "MeshBatch source_hash")
            data = read(args.building/gpu)
            count = int(row["indices"])
            require(0 < count and count % 3 == 0 and len(data) == count*28,
                    "A05 GPU stream shape")
            org = [int(row["origin_"+k]) for k in "xyz"]
            require(struct.unpack_from("<qq",raw,34) == key and
                    struct.unpack_from("<qqq",raw,82) == tuple(org), "A05 MeshBatch origin")
            expected.append(dict(kind=4 if kind=="building" else 10,sourceHash=expected_source,
                                 origin=[str(v) for v in org],count=count,sha256=digest(data)))
    require(seen_terrain == keys and any(e["kind"]==4 for e in expected),
            "incomplete A05 native batches")
    require(sum(e["count"]*28 for e in expected) <= LIMIT, "GPU byte budget")
    check_seams(keys, tiles)
    # First-person view at actual A04 approach, looking toward entrance. This
    # is a render snapshot, not an asserted collision-safe A07 spawn.
    start = approach[0]
    entry = handoff["entrance"]
    yaw = math.degrees(math.atan2(entry[0]-start[0], start[2]-entry[2]))
    camera = dict(worldId=world, eyeCm=[start[0], start[1]+165, start[2]],
                  yawCd=(round(yaw*100)+18000)%36000-18000, pitchCd=0)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out/"data").mkdir()
    (out/"data/manifest.bin").write_bytes(manifest)
    (out/"data/building.c1").write_bytes(building)
    (out/"data/albedo.rgba").write_bytes(albedo)
    (out/"data/roughness.r8").write_bytes(roughness)
    records = [dict(kind=4, path="data/building.c1", sourceHash=source)]
    for x,z in sorted(keys):
        raw, h, _ = tiles[x,z]
        path = f"data/tile-{x}-{z}.c1"
        (out/path).write_bytes(raw)
        records.append(dict(kind=10,path=path,sourceHash=h))
    # A07 recorded positions are diagnostic only. No fake live controller.
    trace = args.building/"a07-trace.csv"
    route = []
    if trace.is_file():
        with trace.open(newline="") as f:
            for i,row in enumerate(csv.DictReader(f)):
                require(i < 100000, "trace row limit")
                if i%6 == 0:
                    point = [float(row[k+"_m"]) for k in "xyz"]
                    require(all(math.isfinite(x) for x in point), "trace nonfinite")
                    route.append([origin[j]+round(v*100)+(165 if j==1 else 0) for j,v in enumerate(point)])
    scene = dict(schema="strata-a02-s1-scene-v1",worldId=world,manifest="data/manifest.bin",
                 records=records,atlas=dict(albedo="data/albedo.rgba",roughness="data/roughness.r8",
                 albedoSha256=digest(albedo),roughnessSha256=digest(roughness),row=mat["final_row"],
                 worldId=world,sourceHash=source),camera=camera,approach=approach,trace=route,expectedBatches=expected,
                 evidence=dict(buildingSource=source, terrainTiles=len(keys), seams="checked",
                 routeScope="recorded A07 building trace if present; not integrated live physics"))
    (out/"scene.json").write_text(json.dumps(scene,indent=2)+"\n")
    for f in ("renderer.js","records.mjs","scene-loader.mjs","camera.mjs","s1.mjs","s1.html"):
        shutil.copyfile(HERE/f,out/("index.html" if f=="s1.html" else f))
    if args.wasm:
        wasm=args.wasm.resolve()
    else:
        subprocess.run(["cargo","+1.85.1","build","--locked","--release","--target","wasm32-unknown-unknown"],cwd=HERE,check=True)
        target=Path(os.environ.get("CARGO_TARGET_DIR",HERE/"target"))
        if not target.is_absolute():
            target=HERE/target
        wasm=target/"wasm32-unknown-unknown/release/strata_a02.wasm"
    raw=read(wasm)
    require(raw[:4]==b"\0asm","not actual WASM")
    (out/"strata_a02.wasm").write_bytes(raw)
    (out/"build.json").write_text(json.dumps({"worldId":world,"buildingSource":source,
        "files":{f.relative_to(out).as_posix():digest(f.read_bytes()) for f in sorted(out.rglob("*")) if f.is_file()}},indent=2)+"\n")
    print(f"A02 staged actual S1 producer records: world={world}, tiles={len(keys)}, building={source}, path={out}")


if __name__ == "__main__":
    main()
