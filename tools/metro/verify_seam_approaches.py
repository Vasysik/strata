"""Independently audit joined planning approaches in a #47 export ZIP.

Usage: python tools/metro/verify_seam_approaches.py EXPORT.zip
Use '-' to read unchanged ZIP bytes from stdin. This reports planning rows
only: endpoints and street/lot IDs are not admission of engineered geometry.
"""
import argparse
import hashlib
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def parse(rows):
    by_kind = defaultdict(list)
    for line in rows.decode().splitlines():
        row = line.split("\t")
        by_kind[row[0]].append(row)
    require(len(by_kind["H"]) == 1, "expected exactly one header")
    head = by_kind["H"][0]
    require(head[6] == "SCENARIO_NOT_CANONICAL", "unexpected export scope")
    region = (int(head[3]), int(head[4]))
    gates = {int(r[1]): r[2] for r in by_kind["G"]}
    centers = {int(r[1]): r[2] for r in by_kind["D"]}
    blocked = {int(r[1]) for r in by_kind["Q"]}
    approaches = {}
    require(len(gates) == len(by_kind["G"]), "duplicate gate")
    require(len(centers) == len(by_kind["D"]), "duplicate district anchor")
    require(len(blocked) == len(by_kind["Q"]), "duplicate blocked gate")
    for row in by_kind["P"]:
        side, district = map(int, row[1:3])
        path = row[5].split(";")
        require(side not in approaches and len(path) >= 2, "invalid approach")
        require(path[0] == centers.get(district), "approach misses district anchor")
        require(path[-1] == gates.get(side), "approach misses shared gate")
        require(all(a != b for a, b in zip(path, path[1:])), "zero-length approach segment")
        approaches[side] = (district, path)
    require(not set(approaches) & blocked, "gate is both blocked and approached")
    require(set(approaches) | blocked == set(gates), "missing gate disposition")
    return region, head[2], gates, approaches, by_kind


def endpoint(approach, rows):
    district, path = approach
    streets = sorted({
        r[2] for r in rows["S"]
        if int(r[1]) == district and path[0] in r[5].split(";")
    })
    street_ids = set(streets)
    lots = sorted(
        ({"id": r[2], "street": r[3], "purpose": r[5], "capacity": int(r[6])}
         for r in rows["L"] if int(r[1]) == district and r[3] in street_ids),
        key=lambda lot: lot["id"],
    )
    return {"district": district, "anchor_cm": path[0], "streets": streets, "lots": lots}


def audit(data):
    regions = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for entry in archive.namelist():
            if not entry.endswith("/metro.tsv"):
                continue
            prefix = entry.removesuffix("metro.tsv")
            members = {}
            for line in archive.read(prefix + "SHA256SUMS").decode().splitlines():
                digest, name = line.split()
                require(name not in members, "duplicate checksum member")
                raw = archive.read(prefix + name)
                require(hashlib.sha256(raw).hexdigest() == digest, f"checksum mismatch: {prefix}{name}")
                members[name] = raw
            require(set(members) == {"metro.tsv", "nature.bin", "water.json", "metrics.json"},
                    "incomplete checksum manifest")
            region, context, gates, approaches, rows = parse(members["metro.tsv"])
            require(region not in regions, "duplicate region")
            regions[region] = context, gates, approaches, rows
    contexts = {entry[0] for entry in regions.values()}
    require(len(contexts) == 1, "expected one shared planning context")
    seams = []
    for (x, z), (_, gates, approaches, rows) in sorted(regions.items()):
        for dx, dz, side, opposite in ((1, 0, 1, 0), (0, 1, 3, 2)):
            neighbor = (x + dx, z + dz)
            if neighbor not in regions:
                continue
            _, other_gates, other_approaches, other_rows = regions[neighbor]
            gate = gates.get(side)
            require(gate == other_gates.get(opposite), "neighbor gate mismatch")
            left, right = approaches.get(side), other_approaches.get(opposite)
            seam = {"regions": [(x, z), neighbor], "gate_cm": gate}
            if left and right:
                path = left[1] + list(reversed(right[1][:-1]))
                require(path.count(gate) == 1, "shared gate must occur once")
                ends = [endpoint(left, rows), endpoint(right, other_rows)]
                seam.update({
                    "status": "paired_proposals_only",
                    "path_cm": path,
                    "ends": ends,
                    "candidate_has_lots_at_both_anchors": all(e["lots"] for e in ends),
                })
            else:
                seam["status"] = "one_sided" if left or right else "no_paired_approach"
            seams.append(seam)
    return {
        "archive_sha256": hashlib.sha256(data).hexdigest(),
        "planning_context": next(iter(contexts)),
        "regions": len(regions),
        "seams": seams,
        "physical_transport_accepted": False,
        "buildings_accepted": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    args = parser.parse_args()
    data = sys.stdin.buffer.read() if args.archive == "-" else Path(args.archive).read_bytes()
    print(json.dumps(audit(data), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
