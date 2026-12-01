"""S1 material package for A02/A10. No legacy fallback on mismatch."""
import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from c1_gallery import id_text, match_history
from acoustics import MATERIALS, room_metadata
from route_cameras import route_views

MAX_BYTES = 64 * 1024 * 1024


def read(path):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("input byte limit")
    return path.read_bytes()


def checked_history(history, handoff, decoded, manifest, exposure):
    world = id_text(decoded["world"])
    parcel = id_text(decoded["parcel"])
    lineage = id_text(decoded["history"])
    if (history["world"] != world or history["manifest"] != manifest.hex()
            or handoff["manifest"] != manifest.hex() or handoff["world"] != world
            or handoff["parcel"] != parcel or handoff["history"] != lineage):
        raise ValueError("A04 selected S1 handoff does not match A01-decoded plan")
    frame = max(history["epochs"], key=lambda e: e["epoch"])
    if frame["epoch"] != decoded["epoch"]:
        raise ValueError("A04 final epoch mismatch")
    # Verify the JSON snapshots refer to the same actual C1 parcel events.
    canonical = {e["id"]: e for e in decoded["parcel_events"]}
    candidate = {e["id"]: e for e in history["events"] if e["parcel"] == parcel}
    if set(canonical) != set(candidate):
        raise ValueError("A04 JSON/C1 parcel event set mismatch")
    for id_, event in canonical.items():
        if any(candidate[id_].get(key) != value for key, value in event.items()):
            raise ValueError("A04 JSON/C1 parcel event mismatch")
    rows, labels, event = match_history(history, world, parcel, lineage, decoded["moisture"], exposure)
    # Age must agree with the committed A04 year labels and the actual build event.
    frames = [(f, p) for f in history["epochs"] for p in f["parcels"]
              if p["id"] == parcel and p["c1_typology"] == 1]
    build = [e for e in canonical.values() if e["kind"] == 6]
    if len(build) != 1 or frames[0][0]["epoch"] != build[0]["epoch"]:
        raise ValueError("ambiguous construction epoch")
    start = frames[0][0]["year"]
    if any(p["age_years"] != f["year"]-start for f,p in frames):
        raise ValueError("age does not match A04 construction year")
    return rows, labels, event


def review_inputs(handoff, decoded, route_dir=None):
    actual = {tuple(t["chunk"]): t for t in decoded["terrain_tiles"]}
    expected = {tuple(t["chunk"]): t for t in handoff["engineered_tiles"]}
    if (len(actual) != len(decoded["terrain_tiles"]) or len(expected) != len(handoff["engineered_tiles"])
            or not set(expected) <= set(actual) or not expected
            or (route_dir is None and set(actual) != set(expected))):
        raise ValueError("A03/A04 engineered tile set mismatch")
    for chunk, tile in expected.items():
        if actual[chunk]["heights"] != tile["surface"] or tile["step_cm"] != 1000:
            raise ValueError("A03/A04 engineered heights mismatch")
    entry = handoff["entrance"]
    approach = handoff["approach"]
    if not approach or any(len(v)!=3 or any(type(n) is not int for n in v) for v in approach):
        raise ValueError("invalid A04 approach")
    # Fixed street-level review viewpoint on the actual A04 approach. Render
    # camera only; never used as a claim of A07 continuous traversal.
    point = min(approach, key=lambda v: abs(math.hypot(v[0]-entry[0],v[2]-entry[2])-3500))
    eye = [point[0], point[1]+170, point[2]]
    dx, dz = entry[0]-eye[0], entry[2]-eye[2]
    distance = math.hypot(dx,dz)
    if not 1200 <= distance <= 6000:
        raise ValueError("no valid fixed art-review viewpoint on A04 approach")
    yaw = round(math.degrees(math.atan2(dx,-dz))*100)
    pitch = round(math.degrees(math.atan2(entry[1]+900-eye[1],distance))*100)
    return dict(worldId=decoded["world"],eyeCm=eye,yawCd=(yaw+18000)%36000-18000,pitchCd=pitch)



def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("history_json", "handoff_json", "building", "terrain", "parcel", "history_record",
                 "manifest", "generator", "parameters", "seed_tool", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--route-dir", type=Path, help="actual passed A05/A07 route evidence; enables interior captures")
    p.add_argument("--tiles", nargs="+", required=True, type=Path, help="exact selected engineered C1 TerrainTiles")
    p.add_argument("--exposure", type=int, required=True,
                   help="explicit visual exposure proxy, not canonical climate")
    args = p.parse_args()
    if not 0 <= args.exposure <= 1000:
        p.error("exposure out of range")
    manifest = read(args.manifest)
    history = json.loads(read(args.history_json))
    handoff = json.loads(read(args.handoff_json))
    # A01 decodes and hashes actual BuildingPlan, TerrainQuery, ParcelPlan and
    # HistoryGraph, validates world and commitments, and derives visual_seed.
    decoded = json.loads(subprocess.check_output([
        str(args.seed_tool.resolve()), *map(str, [args.manifest.resolve(),
        args.generator.resolve(), args.parameters.resolve(), args.building.resolve(),
        args.terrain.resolve(), args.parcel.resolve(), args.history_record.resolve(),
        *(tile.resolve() for tile in args.tiles)])], text=True))
    rows, labels, _ = checked_history(history, handoff, decoded, manifest, args.exposure)
    camera = review_inputs(handoff, decoded, args.route_dir)
    views, trace_sha = route_views(args.route_dir, decoded) if args.route_dir else ([], None)
    world, building, parcel, lineage, source = (id_text(decoded[k]) for k in
        ("world", "building", "parcel", "history", "source_hash"))
    seed = decoded["seed"]
    if not 0 <= int(seed) < 2**64:
        raise ValueError("invalid C1 seed")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    subprocess.run(["cargo", "+1.85.1", "run", "--locked", "--release", "--",
                    str(out), seed, *[",".join(map(str, row)) for row in rows]],
                   cwd=HERE.parent, check=True)
    albedo, roughness = read(out/"albedo.rgba"), read(out/"roughness.r8")
    if len(albedo) != 408*204*4 or len(roughness) != 408*204:
        raise ValueError("unexpected atlas length")
    environment = [list(map(int, row.split(","))) for row in
                   (out/"environment.csv").read_text().splitlines()]
    if len(environment)!=3 or any(len(row)!=4 or any(not 0<=v<=1000 for v in row)
                                   for row in environment):
        raise ValueError("invalid Rust atmosphere output")
    rooms = room_metadata(decoded["rooms"])
    acoustic = dict(schema="strata-a06-acoustics-v1", world=world, building=building,
                    source_hash=source, materials=MATERIALS, rooms=rooms,
                    caveat="heuristic empty-room acoustic hints; A10 owns mixer and portal occlusion")
    (out/"acoustics.json").write_text(json.dumps(acoustic, indent=2)+"\n")
    meta = dict(schema="strata-a06-atlas-v1", world=world, parcel=parcel,
                history=lineage, building=building, source_hash=source,
                visual_version=decoded["visual_version"], visual_slot=0, seed=seed,
                width=408, height=204, tile=64, gutter=2, stride=68, repeat_cm=100, final_row=2,
                repeat_cm_status="proposed S1 review scale, not canonical geometry",
                history_rows=rows, labels=labels, environment=environment,
                environment_fields=["vegetation","cloud","fog","rain"], terrain_source=decoded["terrain_source"],
                terrain_quality=decoded["terrain_quality"], parcel_source=decoded["parcel_source"],
                history_source=decoded["history_source"], tiles=decoded["tiles"],
                albedo=dict(path="albedo.rgba", format="rgba8-srgb",
                            sha256=hashlib.sha256(albedo).hexdigest()),
                roughness=dict(path="roughness.r8", format="r8-linear",
                               sha256=hashlib.sha256(roughness).hexdigest()),
                acoustics=dict(path="acoustics.json",
                               sha256=hashlib.sha256(read(out/"acoustics.json")).hexdigest()))
    (out/"material-atlas.json").write_text(json.dumps(meta, indent=2)+"\n")
    records = out/"records"
    records.mkdir(exist_ok=True)
    (out/"manifest.bin").write_bytes(manifest)
    shutil.copyfile(args.building, records/"building.c1")
    entries = [dict(kind=4,path="records/building.c1",sourceHash=source)]
    for i, (path, tile) in enumerate(zip(args.tiles, decoded["terrain_tiles"], strict=True)):
        name = f"terrain-{i}.c1"
        shutil.copyfile(path, records/name)
        entries.append(dict(kind=10,path="records/"+name,sourceHash=tile["source_hash"]))
    review = dict(schema="strata-a06-a02-review-v1", expected={k:meta[k] for k in
        ("world","building","parcel","source_hash")}, records=entries, camera=camera,
        interior_views=views, route_trace_sha256=trace_sha)
    (out/"review.json").write_text(json.dumps(review,indent=2)+"\n")
    shutil.copyfile(HERE/"a02_materials.mjs", out/"a02_materials.mjs")
    print("A06 package:", world, source, out)


if __name__ == "__main__":
    main()
