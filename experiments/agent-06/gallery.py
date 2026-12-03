"""Offline art-review adapter for pinned A04 fixture JSON and A05 exported OBJ."""
import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

from c1_gallery import match_history, source_components, triangles

HERE = Path(__file__).resolve().parent
LIMIT = 16 * 1024 * 1024


def read(path):
    if path.stat().st_size > LIMIT:
        raise ValueError("input exceeds 16 MiB")
    return path.read_bytes()


def history_rows(data, ages, moisture, exposure):
    if data["schema"] != "a04-fixture-v1":
        raise ValueError("unsupported A04 fixture schema")
    events = {e["id"]: e for e in data["events"]}
    if len(events) != len(data["events"]):
        raise ValueError("duplicate event ID")
    # Prefer an actual panel building that survived through the decline.
    choices = sorted(
        (e for e in events.values()
         if e["typology"] == "panel housing" and e["decay_signal"] > 0),
        key=lambda e: e["id"],
    )
    if not choices:
        raise ValueError("no surviving panel housing decay event")
    final = choices[0]
    birth = final
    while birth["predecessor"] is not None:
        previous = events[birth["predecessor"]]
        if (previous["era"] >= birth["era"] or previous["town"] != birth["town"]
                or previous["footprint"] != birth["footprint"]):
            raise ValueError("invalid event lineage")
        birth = previous
    middle = final["era"] - 1
    if not birth["era"] < middle < final["era"]:
        raise ValueError("not enough operation history")
    snapshots = {s["era"]: s for s in data["snapshots"]}
    rows = []
    labels = []
    for i, era in enumerate((birth["era"], middle, final["era"])):
        towns = [t for t in snapshots[era]["towns"] if t["id"] == final["town"]]
        if len(towns) != 1 or not 0 <= towns[0]["maintenance"] <= 100:
            raise ValueError("missing or invalid A04 maintenance")
        maintenance = towns[0]["maintenance"] * 10
        rows.append([ages[i], moisture, exposure, maintenance, int(i == 2)])
        labels.append(f"Era {era} · age {ages[i]} y · maintenance {maintenance}/1000")
    return rows, labels, final["id"]


def geometry(obj):
    points, packed = [], []
    material = None
    for line in obj.splitlines():
        bits = line.split()
        if not bits or bits[0].startswith("#"):
            continue
        if bits[0] == "v":
            if len(bits) != 4 or len(points) >= 262144:
                raise ValueError("vertex limit or unsupported OBJ")
            pos = tuple(map(float, bits[1:]))
            if not all(math.isfinite(x) and abs(x) <= 10000 for x in pos):
                raise ValueError("invalid OBJ coordinate")
            points.append(pos)
        elif bits[0] == "g":
            if len(bits) != 2:
                raise ValueError("expected A05 component group")
            # Legacy A05 fixture uses concrete for all solids except metal
            # balcony rails. OBJ v1 does not export material IDs.
            material = 4 if "balcony-rail-" in bits[1] else 1
        elif bits[0] == "f":
            if material is None or len(bits) != 4 or len(packed) >= 3 * 7 * 262144:
                raise ValueError("triangle limit or unsupported OBJ")
            ids = [int(x) for x in bits[1:]]
            if any(not 1 <= i <= len(points) for i in ids):
                raise ValueError("invalid OBJ index")
            a, b, c = [points[i - 1] for i in ids]
            u = [b[i] - a[i] for i in range(3)]
            v = [c[i] - a[i] for i in range(3)]
            n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
            length = math.hypot(*n)
            if length <= 1e-8:
                raise ValueError("degenerate A05 triangle")
            for point in (a, b, c):
                packed.extend((*point, *(x/length for x in n), material))
        else:
            raise ValueError(f"unsupported OBJ statement: {bits[0]}")
    if not packed:
        raise ValueError("empty mesh")
    return finish_geometry(points, packed)


def finish_geometry(points, packed):
    low = [min(v[i] for v in points) for i in range(3)]
    high = [max(v[i] for v in points) for i in range(3)]
    center = [(a+b)/2 for a, b in zip(low, high)]
    # Display-only asphalt ground, independent of A05 building and collision.
    y = 0.0
    x0, x1 = low[0]-8, high[0]+8
    z0, z1 = low[2]-8, high[2]+8
    for x,z in [(x0,z0),(x0,z1),(x1,z1),(x0,z0),(x1,z1),(x1,z0)]:
        packed.extend((x,y,z,0,1,0,3))
    return packed, center, max(b-a for a,b in zip(low,high)), [x0,x1,z0,z1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("obj", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--c1", action="store_true", help="A04 S1 JSON and A05 S1 export directory")
    parser.add_argument("--ages", nargs=3, type=int,
                        help="explicit review age labels, not a canonical epoch calendar")
    parser.add_argument("--moisture", type=int, required=True)
    parser.add_argument("--exposure", type=int, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if not (0 <= args.moisture <= 1000 and 0 <= args.exposure <= 1000
            and 0 <= args.seed < 2**64):
        parser.error("invalid exposure inputs")
    history = read(args.history)
    if args.c1:
        if args.ages is not None:
            parser.error("C1 ages come from A04; --ages forbidden")
        record = read(args.obj/"building.c1")
        csv_bytes = read(args.obj/"mesh-source.csv")
        metadata = read(args.obj/"metadata.txt").decode("utf-8")
        world, parcel, lineage, source, components = source_components(record, csv_bytes, metadata)
        rows, labels, event = match_history(json.loads(history), world, parcel, lineage,
                                           args.moisture, args.exposure)
        points, packed = triangles(components)
        vertices, center, extent, ground = finish_geometry(points, packed)
        geometry_sha = source
        mode = "C1 source-hash matched review (producer CI pending)"
    else:
        if args.ages is None or not 0 <= args.ages[0] < args.ages[1] < args.ages[2] <= 300:
            parser.error("legacy fixture needs three increasing explicit ages")
        obj = read(args.obj)
        rows, labels, event = history_rows(json.loads(history), args.ages, args.moisture, args.exposure)
        vertices, center, extent, ground = geometry(obj.decode("utf-8"))
        geometry_sha = hashlib.sha256(obj).hexdigest()
        mode = "Legacy comparison (no canonical parcel join)"
    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out.resolve()
    subprocess.run(["cargo", "run", "--locked", "--release", "--", str(out), str(args.seed),
                    *[",".join(map(str, row)) for row in rows]], cwd=HERE, check=True)
    albedo = (out/"albedo.rgba").read_bytes()
    roughness = (out/"roughness.r8").read_bytes()
    if len(albedo) != 408*204*4 or len(roughness) != 408*204:
        raise ValueError("unexpected atlas dimensions")
    env = [list(map(int, row.split(","))) for row in (out/"environment.csv").read_text().splitlines()]
    if len(env) != 3 or any(len(row)!=4 or any(not 0<=x<=1000 for x in row) for row in env):
        raise ValueError("invalid environment rows")
    payload = dict(vertices=vertices, center=center, extent=extent, ground=ground,
                   albedo=albedo.hex(), roughness=roughness.hex(), environment=env, labels=labels,
                   event=event, seed=str(args.seed), historySha=hashlib.sha256(history).hexdigest(),
                   objSha=geometry_sha, mode=mode)
    # No raw user-controlled HTML interpolation. JSON script data cannot close a script tag.
    data = json.dumps(payload, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    html = (HERE/"gallery.html").read_text().replace("/*__A06_DATA__*/null", data)
    (out/"index.html").write_text(html, encoding="utf-8")
    print(f"Gallery: {out/'index.html'}; A04 event {event}; {len(vertices)//21} triangles")


if __name__ == "__main__":
    main()
