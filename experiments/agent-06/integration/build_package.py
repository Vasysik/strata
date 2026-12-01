"""S1 material package for A02/A10. No legacy fallback on mismatch."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from c1_gallery import id_text, match_history
from acoustics import MATERIALS, room_metadata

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
    return match_history(history, world, parcel, lineage, decoded["moisture"], exposure)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("history_json", "handoff_json", "building", "terrain", "parcel", "history_record",
                 "manifest", "generator", "parameters", "seed_tool", "out"):
        p.add_argument(name, type=Path)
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
        args.terrain.resolve(), args.parcel.resolve(), args.history_record.resolve()])], text=True))
    rows, labels, _ = checked_history(history, handoff, decoded, manifest, args.exposure)
    world, building, parcel, lineage, source = (id_text(decoded[k]) for k in
        ("world", "building", "parcel", "history", "source_hash"))
    seed = decoded["seed"]
    if not 0 <= int(seed) < 2**64:
        raise ValueError("invalid C1 seed")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cargo", "+1.85.1", "run", "--locked", "--release", "--",
                    str(out), seed, *[",".join(map(str, row)) for row in rows]],
                   cwd=HERE.parent, check=True)
    albedo, roughness = read(out/"albedo.rgba"), read(out/"roughness.r8")
    if len(albedo) != 408*204*4 or len(roughness) != 408*204:
        raise ValueError("unexpected atlas length")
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
                history_rows=rows, labels=labels, terrain_source=decoded["terrain_source"],
                terrain_quality=decoded["terrain_quality"], parcel_source=decoded["parcel_source"],
                history_source=decoded["history_source"], tiles=decoded["tiles"],
                albedo=dict(path="albedo.rgba", format="rgba8-srgb",
                            sha256=hashlib.sha256(albedo).hexdigest()),
                roughness=dict(path="roughness.r8", format="r8-linear",
                               sha256=hashlib.sha256(roughness).hexdigest()),
                acoustics=dict(path="acoustics.json",
                               sha256=hashlib.sha256(read(out/"acoustics.json")).hexdigest()))
    (out/"material-atlas.json").write_text(json.dumps(meta, indent=2)+"\n")
    shutil.copyfile(HERE/"a02_materials.mjs", out/"a02_materials.mjs")
    print("A06 package:", world, source, out)


if __name__ == "__main__":
    main()
