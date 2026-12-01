"""Bridge actual A04 S1 JSON to A05/A01/A02/A07. No replacement history or terrain."""
import argparse
import json
import os
from pathlib import Path
import subprocess

def checked_hex(value, size):
    if not isinstance(value, str) or len(value) != size * 2 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError(f"expected {size}-byte lowercase hex")
    return value

def choose(document):
    if document.get("schema") != "a04-s1-v2":
        raise ValueError("A04 S1 v2 export required")
    world = checked_hex(document["world"], 32)
    frame = max(document["epochs"], key=lambda e: e["epoch"])
    parcels = sorted((p for p in frame["parcels"] if p.get("c1_typology") == 1), key=lambda p:p["id"])
    if not parcels:
        raise ValueError("no registered historical panel-nine parcel")
    terrain = {(t[0], t[1]): t for t in document["terrain"]}
    events = {event["id"]: event for event in document["events"]}
    for parcel in parcels:
        lo, hi = parcel["footprint"]
        entry = parcel["entrance"]
        if any(len(p) != 3 or any(type(v) is not int for v in p) for p in (lo, hi, entry)):
            raise ValueError("invalid C1 coordinates")
        cx, cz = (lo[0]+hi[0])//2, (lo[2]+hi[2])//2
        if cx % 25000 or cz % 25000:
            raise ValueError("parcel center not on published A03 lattice")
        sample = terrain[(cx//25000,cz//25000)]
        if sample[3] != 1:
            raise ValueError("parcel sample not viable land")
        event = events[parcel["history"]]
        if event["parcel"] != parcel["id"] or event["epoch"] < parcel["birth_epoch"]:
            raise ValueError("parcel history mismatch")
        if entry[1] != sample[2]+parcel["grade_delta_cm"]:
            raise ValueError("parcel engineered grade mismatch")
        yield [world,checked_hex(parcel["id"],32),checked_hex(parcel["history"],32),
               checked_hex(parcel["road"],32),*map(str,lo),*map(str,hi),*map(str,entry),
               str(parcel["birth_epoch"]),str(sample[2]),str(parcel["grade_delta_cm"])]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("history",type=Path)
    parser.add_argument("--manifest",type=Path,help="exact A04 160-byte manifest (not reconstructed)")
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    if args.history.stat().st_size>64*1024*1024:
        raise ValueError("history export exceeds S1 byte limit")
    document=json.loads(args.history.read_text())
    manifest=args.manifest.read_bytes().hex() if args.manifest else document.get("manifest")
    manifest=checked_hex(manifest,160)
    cargo=Path(__file__).resolve().with_name("Cargo.toml")
    args.out.mkdir(parents=True,exist_ok=True)
    failures=[]
    for fields in choose(document):
        folder=args.out/fields[1]
        env=dict(os.environ,A05_OUT=str(folder.resolve()))
        cmd=["cargo","+stable","run","--locked","--manifest-path",str(cargo),"--",manifest,*fields]
        result=subprocess.run(cmd,env=env,check=False)
        if result.returncode:
            failures.append(fields[1])
    if failures:
        raise SystemExit("A05 S1 rejected/failed actual route: "+",".join(failures))

if __name__ == "__main__":
    main()
