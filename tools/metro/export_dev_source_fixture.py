"""Export verified source-only browser pilot data; never precompute geometry.

Usage: python tools/metro/export_dev_source_fixture.py ARTIFACT.zip lot-assignments.tsv
Output includes the exact A03 near tile and the real causal lot-assignment
records for two actual diagonal sites. It contains no vertex/index/solid
arrays or derived BuildingPlan. Digest commitments are not a digital signature.
"""
import argparse
import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

from audit_lot_assignments import verify
from export_dev_exteriors import BytesTable, canonical, digest
from export_neighborhood_intake import intake
from verify_seam_approaches import require
from verify_seam_profile import Tile

PILOT_REGION = (-1, 0)
DISTRICT = 1
RADIUS_CM = 18000
PARCELS = (
    "c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9",
    "2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb",
)


def fixture(raw, assignment_bytes):
    sites = intake(raw, PILOT_REGION, DISTRICT, RADIUS_CM)
    source = {s["parcel_id"]:s for s in sites["sites"]}
    prefix = f"{PILOT_REGION[0]}_{PILOT_REGION[1]}/"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        table = archive.read(prefix+"metro.tsv")
        tile_bytes = archive.read(prefix+"nature.bin")
    rows = [r.split("\t") for r in table.decode().splitlines()]
    terrain = Tile(tile_bytes, rows[0])
    count = verify(BytesTable(table), BytesTable(assignment_bytes))
    require(count > 0, "no verified lot assignments")
    assignments = {r[2]:r for line in assignment_bytes.decode().splitlines()[1:] if (r:=line.split("\t"))}
    lots = {r[2]:r for r in rows if r[0]=="L"}
    streets = {r[2]:r for r in rows if r[0]=="S"}
    epochs = {(r[1],r[2]):r for r in rows if r[0]=="F"}
    selected = []
    for parcel in PARCELS:
        item, assignment = source[parcel], assignments[parcel]
        require(0 not in item["street_heading_xz"], "pilot lot lost diagonal orientation")
        selected.append({
            "intake": item,
            "lot_source_row": lots[parcel],
            "street_source_row": streets[item["street_id"]],
            "street_parent_source_row": streets[assignment[4]] if assignment[4] else None,
            "source_epoch_frame_row": epochs[assignment[5],assignment[6]],
            "verified_assignment_row": assignment,
        })
    payload = {
        "schema": "STRATA_A00_DEV_SOURCE_FIXTURE_V1",
        "scope": "exact actual inputs, no precomputed geometry, no engine admission",
        "archive_sha256": sites["archive_sha256"],
        "metro_tsv_sha256": hashlib.sha256(table).hexdigest(),
        "native_assignments_tsv_sha256": hashlib.sha256(assignment_bytes).hexdigest(),
        "verified_assignments_in_source": count,
        "planning_context_id": sites["planning_context"],
        "nature_context_id": rows[0][1],
        "region": PILOT_REGION, "district": DISTRICT,
        "lookup_radius_cm": RADIUS_CM,
        "anchor_xz_cm": sites["district_anchor_xz_cm"],
        "near_tile": {"format": "STRNATD1", "sha256": terrain.sha,
                      "base64": base64.b64encode(tile_bytes).decode("ascii")},
        "parcels": selected,
        "recipe": {
            "coordinate_order": "x,z,y in centimeters",
            "natural_height": "A03 two-triangle interpolation over the exact near tile; rational clipped footprint extrema",
            "construction": "development-only geometry derived from actual observed lot assignment and natural support; no canonical historical state",
            "producer_code_sha256": hashlib.sha256(Path(__file__).with_name("export_dev_exteriors.py").read_bytes()).hexdigest(),
        },
        "a05_admitted": False, "physics_accepted": False,
    }
    payload["content_sha256"] = digest(b"STRATA/a00-dev-source-fixture/v1", payload)
    return payload


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("assignments", type=Path)
    args=p.parse_args()
    print(canonical(fixture(args.archive.read_bytes(),args.assignments.read_bytes())).decode())
