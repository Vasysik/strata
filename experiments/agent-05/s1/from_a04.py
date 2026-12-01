"""Stage the actual A04 artifact for A05, with no synthetic fallback."""
import argparse
import json
from pathlib import Path
import re
import subprocess

MAX_JSON = 64 * 1024 * 1024
HEX = re.compile(r"[0-9a-f]+")
NAME = re.compile(r"[a-z0-9.-]+\.bin")

def load(path):
    if path.stat().st_size > MAX_JSON:
        raise ValueError(f"oversize producer artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

def checked_hex(value, size):
    if not isinstance(value, str) or len(value) != size * 2 or not HEX.fullmatch(value):
        raise ValueError(f"expected {size}-byte lowercase hex")
    return value

def filename(value):
    if not isinstance(value, str) or not NAME.fullmatch(value) or ".." in value:
        raise ValueError("unexpected A04 record filename")
    return value

def point(value):
    if not isinstance(value, list) or len(value) != 3 or any(type(v) is not int or abs(v) > 10**12 for v in value):
        raise ValueError("invalid C1 coordinates")
    return value

def prepare(src, manifest):
    history = load(src / "history.json")
    handoff = load(src / "handoff.json")
    records = load(src / "records.json")
    if history.get("schema") != "a04-s1-v2":
        raise ValueError("A04 S1 v2 export required")
    if len(manifest) != 160 or (src / "manifest.bin").read_bytes() != manifest:
        raise ValueError("A04 exact manifest mismatch")
    world = checked_hex(history["world"], 32)
    if records["world"] != world or handoff["world"] != world:
        raise ValueError("A04 WorldId mismatch")
    if history["manifest"] != manifest.hex() or handoff["manifest"] != manifest.hex():
        raise ValueError("A04 manifest bytes mismatch")
    pid = checked_hex(handoff["parcel"], 32)
    hid = checked_hex(handoff["history"], 32)
    road = checked_hex(handoff["road"], 32)
    if records["selected_parcel"] != pid or records["selected_history"] != hid:
        raise ValueError("selected record mismatch")
    frame = max(history["epochs"], key=lambda e: e["epoch"])
    parcels = [p for p in frame["parcels"] if p["id"] == pid]
    if len(parcels) != 1:
        raise ValueError("selected parcel missing/duplicate")
    parcel = parcels[0]
    if parcel["c1_typology"] != 1 or parcel["history"] != hid or parcel["road"] != road:
        raise ValueError("selected historical panel/lineage mismatch")
    lo, hi = map(point, parcel["footprint"])
    entry = point(parcel["entrance"])
    if entry != point(handoff["entrance"]):
        raise ValueError("entrance mismatch")
    cx, cz = (lo[0]+hi[0])//2, (lo[2]+hi[2])//2
    if cx % 25000 or cz % 25000:
        raise ValueError("parcel center not on published A03 lattice")
    samples = [t for t in history["terrain"] if t[0:2] == [cx//25000,cz//25000]]
    if len(samples) != 1 or samples[0][3] != 1:
        raise ValueError("parcel natural sample not viable land")
    natural = samples[0][2]
    if type(natural) is not int or natural + parcel["grade_delta_cm"] != entry[1]:
        raise ValueError("natural/engineered grade mismatch")
    event = [e for e in history["events"] if e["id"] == hid]
    if len(event) != 1 or event[0]["parcel"] != pid:
        raise ValueError("parcel history mismatch")
    graph = [g for g in records["graphs"] if g["region"] == parcel["region"]]
    if len(graph) != 1:
        raise ValueError("selected region graph absent/duplicate")
    graph = graph[0]
    path = handoff["approach"]
    if not isinstance(path, list) or not 2 <= len(path) <= 4096:
        raise ValueError("missing actual A04 road approach")
    path = list(map(point, path))
    if path[0][::2] != point(parcel["road_anchor"])[::2]:
        raise ValueError("approach not anchored to historical road")
    if path[-1][::2] != entry[::2] or abs(path[-1][1] - entry[1]) > 5:
        raise ValueError("approach not connected to selected entrance")
    lines = [
        f"world {world}",
        f"parcel {pid} {checked_hex(records['parcel_hash'],32)}",
        f"history {hid} {filename(graph['file'])} {checked_hex(graph['hash'],32)}",
        f"road {road}",
        f"natural_y {natural}",
    ]
    lines.extend("point " + " ".join(map(str,p)) for p in path)
    for field, kind, hash_field, max_count in [
        ("tiles","tile","hash",512),
        ("grade_bodies","grade","sha256",4096),
    ]:
        entries = records[field]
        if not isinstance(entries,list) or not 1 <= len(entries) <= max_count:
            raise ValueError(f"missing/oversize {field}")
        for e in entries:
            name = filename(e["file"])
            if not (src / name).is_file():
                raise ValueError(f"producer record missing: {name}")
            lines.append(f"{kind} {name} {checked_hex(e[hash_field],32)}")
    return "\n".join(lines)+"\n"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("a04_artifact",type=Path,help="A04 build.sh output directory")
    parser.add_argument("--manifest-dir",type=Path,required=True,help="A01 manifest tool output")
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    src=args.a04_artifact.resolve()
    shared=args.manifest_dir.resolve()
    out=args.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError("refusing to overwrite an existing A05 artifact")
    out.mkdir(parents=True,exist_ok=True)
    manifest=shared/"manifest.bin"
    index=out/"handoff.tsv"
    index.write_text(prepare(src,manifest.read_bytes()),encoding="ascii")
    cargo=Path(__file__).resolve().with_name("Cargo.toml")
    cmd=["cargo","+1.85.1","run","--locked","--release","--manifest-path",str(cargo),"--",
         str(manifest),str(shared/"S1-GENERATOR-v1.txt"),str(shared/"S1-PARAMS-v1.txt"),
         str(src),str(index),str(out)]
    result=subprocess.run(cmd,check=False)
    if result.returncode:
        raise SystemExit(result.returncode)

if __name__ == "__main__":
    main()
