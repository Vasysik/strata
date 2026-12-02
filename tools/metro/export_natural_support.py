"""Compute continuous A03 natural support extrema for source-bound organic parcels.

A support receipt is not a foundation design or BuildingPlan. This tool
never creates fill, cut, entrances, building IDs, or causal event records.
"""
import argparse
import io
import json
import zipfile
from fractions import Fraction
from pathlib import Path

from export_neighborhood_intake import intake
from verify_seam_approaches import require
from verify_seam_profile import SIDE, TILE_STEP, Tile, WET_LIMIT


def cross(a, b, p):
    return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])


def clip(poly, a, b):
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        u, v = cross(a, b, p), cross(a, b, q)
        if u >= 0:
            out.append(p)
        if (u < 0 < v) or (v < 0 < u):
            t = Fraction(u, u-v)
            out.append(tuple(x + (y-x)*t for x, y in zip(p, q)))
    return out


def area2(poly):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(poly, poly[1:] + poly[:1])))


def bbox(polygon):
    xs, zs = zip(*polygon)
    return min(xs), max(xs), min(zs), max(zs)


def support(tile, poly):
    x0, x1, z0, z1 = bbox(poly)
    ox, oz = tile.origin
    xs = ((x0-ox)//TILE_STEP, (x1-ox)//TILE_STEP)
    zs = ((z0-oz)//TILE_STEP, (z1-oz)//TILE_STEP)
    require(min(xs+zs) >= 0 and max(xs+zs) < SIDE-1, "parcel leaves exact natural tile")
    result = []
    wet = False
    covered = 0
    for j in range(zs[0], zs[1]+1):
        for i in range(xs[0], xs[1]+1):
            x, z = ox+i*TILE_STEP, oz+j*TILE_STEP
            a, b, c, d = (x,z), (x+TILE_STEP,z), (x,z+TILE_STEP), (x+TILE_STEP,z+TILE_STEP)
            for coords, indices in (
                ((a,b,c), ((i,j),(i+1,j),(i,j+1))),
                ((b,d,c), ((i+1,j),(i+1,j+1),(i,j+1))),
            ):
                p = poly
                for s,t in zip(coords, coords[1:]+coords[:1]):
                    p = clip(p, s, t)
                if len(p)<3 or not area2(p):
                    continue
                covered += area2(p)
                cells = [tile.cell(*index) for index in indices]
                for point in p:
                    weights = [cross(coords[k-2], coords[k-1], point) for k in range(3)]
                    require(min(weights) >= 0 and sum(weights) == TILE_STEP**2, "bad clipped barycentrics")
                    result.append(Fraction(sum(v[0]*w for v,w in zip(cells,weights)), TILE_STEP**2))
                # Conservative rejection: no building support claim on any triangle
                # carrying a channel, standing water, unresolved basin or flood risk.
                wet |= any(k != 0 or f & 2 or flood >= WET_LIMIT for _, _, flood, k, f in cells)
    projected = area2(poly)
    require(projected > 0 and covered == projected and result, "incomplete natural coverage")
    return min(result), max(result), wet, projected


def emit(data, region, district, radius):
    carry = intake(data, region, district, radius)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        prefix = f"{region[0]}_{region[1]}/"
        head = archive.read(prefix+"metro.tsv").decode().splitlines()[0].split("\t")
        tile = Tile(archive.read(prefix+"nature.bin"), head)
    candidates = []
    for site in carry["sites"]:
        low, high, wet, area = support(tile, [tuple(p) for p in site["ordered_corners_xz_cm"]])
        relief = high-low
        # The older A05 uses a provisional 120 cm grade-extrema span gate;
        # this filters natural-only candidates, not substitutes an engineered grade receipt.
        if not wet and not site["natural_wetness_detected_at_sample"] and relief <= 120:
            candidates.append({
                **site, "natural_floor_extrema_cm": [str(low), str(high)],
                "natural_relief_cm": str(relief), "polygon_area_cm2": str(Fraction(area,2)),
            })
    chosen = {}
    for c in candidates:
        use = "housing" if c["organic_purpose"] == "housing" else "service_or_workshop"
        chosen.setdefault(use, c)
    return {
        "status": "needs_causal_events_and_engineered_support",
        "buildings_accepted": False, "physics_accepted": False,
        "archive_sha256": carry["archive_sha256"], "planning_context": carry["planning_context"],
        "nature_tile_sha256": carry["nature_tile_sha256"],
        "region": region, "district": district, "district_anchor_xz_cm": carry["district_anchor_xz_cm"],
        "natural_candidate_count": len(candidates), "selected_for_actual_producer": chosen,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive")
    p.add_argument("rx", type=int)
    p.add_argument("rz", type=int)
    p.add_argument("district", type=int)
    p.add_argument("--radius-cm", type=int, default=18000)
    args = p.parse_args()
    print(json.dumps(emit(Path(args.archive).read_bytes(),(args.rx,args.rz),args.district,args.radius_cm),
                     sort_keys=True, indent=2))
