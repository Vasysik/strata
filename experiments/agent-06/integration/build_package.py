"""S1 material package for A02/A10. Refuse mismatched producer inputs."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from c1_gallery import id_text, match_history, source_components
from acoustics import MATERIALS, room_metadata

VERSION = 2
SLOT = 0  # one building atlas; same seed across three historical rows
MAX_BYTES = 16 * 1024 * 1024


def read(path):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("input byte limit")
    return path.read_bytes()


def checked_sample(history, world, parcel_id, sample):
    """A03 producer JSON handoff; canonical query bytes/codec remain A01/A03-owned."""
    frame = max(history["epochs"], key=lambda e: e["epoch"])
    parcels = [p for p in frame["parcels"] if p["id"] == parcel_id]
    if len(parcels) != 1:
        raise ValueError("selected parcel missing")
    p = parcels[0]
    lo, hi = p["footprint"]
    x, z = (lo[0]+hi[0])//2, (lo[2]+hi[2])//2
    if (sample["world"] != world or sample["x_cm"] != x or sample["z_cm"] != z
            or sample["epoch"] != frame["epoch"] or sample["layer"] != 0
            or sample["natural_y_cm"] + p["grade_delta_cm"] != p["entrance"][1]):
        raise ValueError("A03 query does not describe chosen parcel")
    moisture = sample["moisture"]
    if type(moisture) is not int or not 0 <= moisture <= 1000:
        raise ValueError("invalid A03 moisture")
    if sample["quality"] not in (0, 1):
        raise ValueError("invalid A03 quality")
    id_text(sample["source_hash"])
    return moisture


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("history", "building", "terrain", "manifest", "generator", "parameters", "seed_tool", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--exposure", type=int, required=True,
                   help="explicit visual exposure proxy, not canonical climate")
    args = p.parse_args()
    if not 0 <= args.exposure <= 1000:
        p.error("exposure out of range")
    history = json.loads(read(args.history))
    record = read(args.building/"building.c1")
    world, parcel, lineage, source, components = source_components(
        record, read(args.building/"mesh-source.csv"), read(args.building/"metadata.txt").decode())
    building = id_text(record[34:66].hex())
    sample = json.loads(read(args.terrain))
    moisture = checked_sample(history, world, parcel, sample)
    rows, labels, _ = match_history(history, world, parcel, lineage, moisture, args.exposure)
    # A01 validates exact manifest commitments and computes C1 domain hash.
    seed_world, seed = subprocess.check_output([
        str(args.seed_tool.resolve()), str(args.manifest.resolve()),
        str(args.generator.resolve()), str(args.parameters.resolve()),
        building, str(VERSION), str(SLOT)], text=True).split()
    if seed_world != world or not 0 <= int(seed) < 2**64:
        raise ValueError("A01 manifest/visual seed mismatch")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cargo", "+1.85.1", "run", "--locked", "--release", "--",
                    str(out), seed, *[",".join(map(str, row)) for row in rows]],
                   cwd=HERE.parent, check=True)
    albedo, roughness = read(out/"albedo.rgba"), read(out/"roughness.r8")
    if len(albedo) != 408*204*4 or len(roughness) != 408*204:
        raise ValueError("unexpected atlas length")
    rooms = room_metadata(record, len(components))
    acoustic = dict(schema="strata-a06-acoustics-v1", world=world, building=building,
                    source_hash=source, materials=MATERIALS, rooms=rooms,
                    caveat="heuristic empty-room acoustic hints; A10 owns mixer and portal occlusion")
    (out/"acoustics.json").write_text(json.dumps(acoustic, indent=2)+"\n")
    meta = dict(schema="strata-a06-atlas-v1", world=world, parcel=parcel,
                history=lineage, building=building, source_hash=source,
                visual_version=VERSION, visual_slot=SLOT, seed=seed, width=408, height=204,
                tile=64, gutter=2, stride=68, repeat_cm=100, final_row=2,
                repeat_cm_status="proposed S1 review scale, not canonical geometry",
                history_rows=rows, labels=labels, terrain_source=sample["source_hash"],
                terrain_quality=sample["quality"], terrain_input_status="producer JSON; source hash asserted, canonical sample bytes not independently audited",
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
