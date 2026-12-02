"""Export real authored-by-history site inputs for one #47 neighborhood.

This proves provenance and enumerates missing A05 fields. It is not a
BuildingPlan producer; natural samples cannot be called engineered support.
"""
import argparse
import io
import json
import zipfile
from pathlib import Path

from verify_seam_approaches import audit, parse, require
from verify_seam_profile import Tile, coords


def distance2(a, b):
    return sum((u-v)**2 for u, v in zip(a, b))


def exactly_on_segment(p, a, b):
    dx, dz = b[0]-a[0], b[1]-a[1]
    px, pz = p[0]-a[0], p[1]-a[1]
    return (dx*pz == dz*px and 0 <= dx*px + dz*pz <= dx*dx + dz*dz
            and (dx != 0 or dz != 0))


def intake(data, region, district, radius_cm):
    receipt = audit(data)
    require(0 < radius_cm <= 100000, "invalid neighborhood radius")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        prefix = f"{region[0]}_{region[1]}/"
        raw_tsv = archive.read(prefix + "metro.tsv")
        tile = Tile(archive.read(prefix + "nature.bin"), raw_tsv.decode().splitlines()[0].split("\t"))
    r, context, _, _, rows = parse(raw_tsv)
    require(r == region and context == receipt["planning_context"], "site source mismatch")
    anchor = {int(row[1]): coords(row[2]) for row in rows["D"]}.get(district)
    require(anchor is not None, "requested district has no authored anchor")
    streets = {row[2]: row for row in rows["S"] if int(row[1]) == district}
    require(len(streets) == sum(int(row[1]) == district for row in rows["S"]), "duplicate street IDs")
    sites = []
    rejected = []
    ids = set()
    for row in rows["L"]:
        if int(row[1]) != district:
            continue
        _, _, lot, street, born, purpose, capacity, polygon, access = row
        require(lot not in ids, "duplicate lot ID")
        ids.add(lot)
        attachment, entrance = map(coords, access.split(";"))
        if distance2(entrance, anchor) > radius_cm**2:
            continue
        corners = list(map(coords, polygon.split(";")))
        a, b = map(coords, streets[street][5].split(";"))
        if not exactly_on_segment(attachment, a, b):
            rejected.append({"parcel_id": lot, "reason": "attachment not on exact source street segment"})
            continue
        require(len(set(corners)) == 4 and len(corners) == 4, "expected oriented four-corner parcel")
        require(int(capacity) > 0 and purpose in ("housing", "public", "workshop"), "invalid input program")
        points = [attachment, entrance, *corners]
        sampled = [tile.ground(*p) for p in points]
        sites.append({
            "parcel_id": lot, "street_id": street, "parcel_birth_epoch": int(born),
            "organic_purpose": purpose, "organic_capacity_raw": int(capacity),
            "ordered_corners_xz_cm": corners, "road_attachment_xz_cm": attachment,
            "entrance_xz_cm": entrance, "street_heading_xz": (b[0]-a[0], b[1]-a[1]),
            "natural_samples_xzy_cm": [(*p, y) for p, (y, _) in zip(points, sampled)],
            "natural_wetness_detected_at_sample": any(w for _, w in sampled),
            "admission": "blocked_missing_producer_records",
        })
    sites.sort(key=lambda s: (distance2(s["entrance_xz_cm"], anchor), s["parcel_id"]))
    return {
        "status": "blocked_missing_producer_records",
        "buildings_accepted": False, "physics_accepted": False,
        "archive_sha256": receipt["archive_sha256"], "planning_context": context,
        "nature_tile_sha256": tile.sha, "region": region, "district": district,
        "district_anchor_xz_cm": anchor, "radius_cm": radius_cm, "sites": sites,
        "rejected_source_lots": sorted(rejected, key=lambda s: s["parcel_id"]),
        "producer_blockers": {
            "A04": "construction/state IDs, event subjects and epochs, abandonment/maintenance, technology, capacity units, area budget and feasible causal design bounds",
            "A03": "engineered near-terrain attachment XYZ and grade bounds, exact support footprint/stair maxima and wet clearance",
            "A05": "orientation-aware BuildingPlan adapter and 3D support/clearance for overlapping projections at different heights, no AABB flattening",
            "A01": "dedicated context/format admission for exact organic sites and compatible colliders; do not bind old DEV plans to this source",
        }
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive")
    p.add_argument("rx", type=int)
    p.add_argument("rz", type=int)
    p.add_argument("district", type=int)
    p.add_argument("--radius-cm", type=int, default=18000)
    args = p.parse_args()
    print(json.dumps(intake(Path(args.archive).read_bytes(), (args.rx, args.rz),
                            args.district, args.radius_cm), sort_keys=True, indent=2))
