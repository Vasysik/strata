"""Summarize real A04 stderr and cross-check the A03 natural evidence.

No terrain generation here. A missing/incomplete selection trace is a failure.
"""
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path


def main():
    nature, log, out = map(Path, sys.argv[1:])
    manifest = (nature / "manifest.bin").read_bytes()
    if len(manifest) != 160:
        raise ValueError("invalid manifest length")
    world = hashlib.sha256(b"STRATA/world/C1\0" + manifest).hexdigest()
    a03 = json.loads((nature / "diagnostics.json").read_text())
    if a03["world"] != world:
        raise ValueError("A03 diagnostic WorldId mismatch")
    with (nature / "cells.csv").open(newline="") as stream:
        cells = {(int(r["x"]),int(r["z"])): r for r in csv.DictReader(stream)}
    if len(cells) != 512:
        raise ValueError("incomplete A03 fixed-region cells")
    lines = log.read_text().splitlines()
    if f"A04_WORLD world={world}" not in lines:
        raise ValueError("A04 diagnostic WorldId mismatch")
    pattern = re.compile(r"A04_CELL x=(-?\d+) z=(-?\d+) y_cm=(-?\d+) slope=(\d+) flood=(\d+) suitability=(\d+) resource_proxy=(\d+) status=(\S+)$")
    regions = {-1: Counter(), 0: Counter()}
    deposits = Counter()
    seen = set()
    for line in lines:
        match = pattern.fullmatch(line)
        if not match:
            continue
        x,z,y,slope,flood,suit,ore = map(int, match.groups()[:7])
        status = match.group(8)
        row = cells[(x,z)]
        if (x,z) in seen:
            raise ValueError("duplicate A04 cell")
        seen.add((x,z))
        expected = tuple(int(row[k]) for k in ("natural_y","slope_permille","flood_risk","suitability"))
        if (y,slope,flood,suit) != expected:
            raise ValueError("A04 cell differs from A03 exact query")
        if ore != {1:250,2:1000}.get(int(row["resource"]),0):
            raise ValueError("resource projection mismatch")
        if row["water_y"] or int(row["biome"]) != 1:
            reason = "water"
        elif flood >= 800:
            reason = "flood"
        elif slope > 160:
            reason = "slope"
        elif suit <= 100:
            reason = "suitability"
        elif x == 0 or z == 0:
            reason = "boundary"
        else:
            reason = "eligible"
        if reason != status:
            raise ValueError("land predicate mismatch")
        if reason not in ("water","flood","slope"):
            deposits[x//16] += ore//50
        regions[x//16][status] += 1
    if seen != set(cells):
        raise ValueError("incomplete A04 natural evidence")
    for rx, counts in regions.items():
        if dict(counts) != a03["regions"][str(rx)]["first_rejection"]:
            raise ValueError("A03/A04 natural exclusion counts differ")
    region_pattern = re.compile(r"A04_REGION rx=(-?\d+) candidates=(\d+) deposit_units=(\d+)$")
    for line in lines:
        match = region_pattern.fullmatch(line)
        if match:
            rx,n,deposit = map(int,match.groups())
            if n != regions[rx]["eligible"] or deposit != deposits[rx]:
                raise ValueError("regional eligibility/resource count mismatch")
    edge_pattern = re.compile(r"A04_EDGE a=\((-?\d+), (-?\d+)\) b=\((-?\d+), (-?\d+)\) rise_cm=(\d+) status=(\S+)$")
    edges = Counter()
    seams = {"road": [], "rail": []}
    for line in lines:
        match = edge_pattern.fullmatch(line)
        if not match:
            continue
        ax,az,bx,bz,rise = map(int,match.groups()[:5])
        status = match.group(6)
        if rise != abs(int(cells[ax,az]["natural_y"])-int(cells[bx,bz]["natural_y"])):
            raise ValueError("edge height mismatch")
        edges[status] += 1
        if ax == -1 and bx == 0 and az == bz:
            if status in ("rail-rise","road-and-rail"):
                seams["road"].append(az)
            if status == "road-and-rail":
                seams["rail"].append(az)
    if sum(edges.values()) != 976:
        raise ValueError("missing fixed-grid edge evidence")
    for label in seams:
        if sorted(seams[label]) != a03["reachability"][label]["seam_edges_z"]:
            raise ValueError("seam reachability mismatch")
    pair_states = Counter()
    parcel_rejections = Counter()
    for line in lines:
        if line.startswith("A04_PAIR "):
            status = re.search(r"status=([^ ]+)",line)
            if status:
                pair_states[status.group(1)] += 1
        if line.startswith("A04_PARCEL ") and "status=rejected" in line:
            reason = line.split(" reason=",1)[-1].split(" counts=",1)[0].split(":",1)[0]
            parcel_rejections[reason] += 1
    summaries = [line for line in lines if line.startswith("A04_SUMMARY ")]
    if len(summaries) != 1:
        raise ValueError("selection did not complete with a deterministic result")
    summary = summaries[0]
    result = {
        "world": world, "source": "actual A03 query records and A04 selection trace",
        "regions": {str(rx): {"exclusions": dict(c), "deposit_units": deposits[rx]}
                    for rx,c in regions.items()},
        "edge_status": dict(edges), "seams": seams, "pair_status": dict(pair_states),
        "parcel_rejections": dict(parcel_rejections), "summary": summary,
        "accepted": summary.endswith("status=selected"),
    }
    out.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
