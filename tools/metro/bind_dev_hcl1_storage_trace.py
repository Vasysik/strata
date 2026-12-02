"""Bind a fictional household repair clue to actual HCL1 resident storage."""
import argparse
import hashlib
import json
from pathlib import Path

PARCEL = "dd6356429b38b57db5fbaf5bd021a20066ab4e176dfba966193bfaece46a0623"
PINS = {
    "cut": "c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9",
    "lower": "0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b",
    "upper": "fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305",
    "firefox": "fa38ddf25f8d47bcfe400b0532784a007867c26763229a46501402fe1f0d31c7",
    "chromium": "1776d9884e3a60e73e5c04fe478ce9b411dfa1966c4eb80a0b76f04b81fc2e7a",
}
RUN = "46977530888"
CONTEXT = "93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0"


def require(predicate, problem):
    if not predicate:
        raise ValueError(problem)


def checked(name, raw):
    require(hashlib.sha256(raw).hexdigest() == PINS[name], "unverified " + name)
    return json.loads(raw)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(tag, obj):
    return hashlib.sha256(tag.encode() + b"\0" + encode(obj)).hexdigest()


def convex_contains(poly, corners):
    for x, z in corners:
        sides = [(b[0]-a[0])*(z-a[1])-(b[1]-a[1])*(x-a[0])
                 for a,b in zip(poly, poly[1:]+poly[:1])]
        if min(sides) < 0 < max(sides):
            return False
    return True


def overlap(a, b):
    for poly in (a, b):
        for v,w in zip(poly, poly[1:]+poly[:1]):
            nx,nz = v[1]-w[1], w[0]-v[0]
            m,n = ([x*nx+z*nz for x,z in p] for p in (a,b))
            if max(m) <= min(n) or max(n) <= min(m):
                return False
    return True


def standing(lower, upper, feet):
    x,z,y = feet
    box = [(x+dx,z+dz) for dx,dz in [(-30,-30),(30,-30),(30,30),(-30,30)]]
    support = []
    for group, plan in [("lower", lower), ("upper", upper)]:
        for i,s in enumerate(plan["raw_development_collision_solids"]):
            require(s["xz_denominator"] == 1, "unsupported cellar coordinates")
            lo,hi = s["y_range_cm"]
            corners = s["corners_xz_numerator_cm"]
            if lo < y+180 and y < hi:
                require(not overlap(corners, box), "blocked standing volume")
            if group == "lower" and s["role"] == "foundation-bearing-raft" and hi == y:
                if convex_contains(corners, box):
                    support.append(i)
    require(len(support) == 1, "no unique floor support")
    return support[0]


def verify_browser(j, browser, floor, endpoint):
    require(j["browser"] == browser, "wrong browser evidence")
    phases = [j[k] for k in ("street", "foyer", "room", "cellar", "returned")]
    require([n["tick"] for n in phases] == sorted({n["tick"] for n in phases})
            and all(n["contextId"] == CONTEXT and not n["canonicalWorld"] for n in phases),
            "different game or invalid route progression")
    n = j["cellar"]
    e = n["engine"]
    px,py,pz = n["feet"]
    ex,ez,ey = endpoint
    require(py == floor == ey and (px-ex)**2+(pz-ez)**2 <= 25**2
            and e["grounded"] and not e["blocked"] and e["recoveries"] == "0"
            and e["cutActive"] and e["originalTargetColumns"] == 0
            and e["backend"] == "WebGL2" and PARCEL in e["visibleRawParcels"]
            and all(PINS[key] in e["sourceHashes"] for key in ("cut", "lower", "upper")),
            "cellar not reached with actual cut, support, and geometry")
    return [px,pz,py]


def bind(cut_raw, lower_raw, upper_raw, firefox_raw, chromium_raw):
    cut,lower,upper,ff,ch = [checked(name, raw) for name,raw in zip(
        PINS, (cut_raw, lower_raw, upper_raw, firefox_raw, chromium_raw))]
    require(all(p["parcel_id"] == PARCEL for p in (cut,lower,upper))
            and cut["basement_raw_sha256"] == upper["basement_raw_sha256"] == PINS["lower"]
            and upper["assignment_id"] == lower["assignment_id"]
            and upper["source_epoch"] == lower["source_epoch"]
            and upper["source_nature_sha256"] == lower["source_nature_sha256"],
            "inconsistent HCL1 lineage")
    require("resident-storage-and-repair" in lower["room_program"]
            and len(lower["route_xzy_cm"]) == upper["preserved_lower_route_points"],
            "missing verified residential storage route")
    endpoint = lower["route_xzy_cm"][-1]
    fixtures = {role:[i for i,r in enumerate(lower["raw_development_collision_solids"])
                      if r["role"] == role]
                for role in ("repair-bench", "resident-cellar-shelving")}
    require(all(len(ids) == 1 for ids in fixtures.values()), "missing functional storage fixtures")
    feet = {name: verify_browser(j, name, lower["finished_basement_y_cm"], endpoint)
            for name,j in [("firefox",ff),("chromium",ch)]}
    x,z,y = endpoint
    wall = [r for r in lower["raw_development_collision_solids"]
            if r["role"] in ("storage-bearing-left", "storage-bearing-right")]
    require(len(wall) == 2 and x+30 < min(k[0] for s in wall for k in s["corners_xz_numerator_cm"]),
            "anchor not in storage beyond its doorway")
    support = {standing(lower, upper, p) for p in [endpoint,*feet.values()]}
    require(len(support) == 1, "storage walk evidence not on common support")
    location = {"parcel_id": PARCEL, "assignment_id": lower["assignment_id"],
                "source_epoch": lower["source_epoch"], "nature_sha256": lower["source_nature_sha256"],
                "room_program": "resident-storage-and-repair", "anchor_xzy_cm": endpoint,
                "support_solid_index": support.pop(),
                "related_fixture_solid_indices": {role:ids[0] for role,ids in fixtures.items()}}
    trace = {"kind": "household_repair_storage_note",
             "provenance": "fictional_dev_simulation",
             "text_ru": ("В подвале чинили табуретки и складывали запасные детали. "
                         "На полке оставляли фонарь и батарейки на случай отключения света."),
             "claims": {"documented_residents": False, "calendar_year": None,
                        "built_metro_or_heat_link": False, "civil_defense_facility": False}}
    result = {"schema": "STRATA_DEV_HCL1_STORAGE_TRACE_V1",
              "scope": "historical_fiction_candidate_not_runtime_admitted",
              "location": {**location,"id":digest("hcl1-storage-location",location)},
              "trace": {**trace,"id":digest("hcl1-storage-trace",[location,trace])},
              "source_sha256": {k:PINS[k] for k in ("cut","lower","upper")},
              "route_evidence": {"actions_run_id":RUN, "context_id":CONTEXT,
                                 "browser_route_sha256": {k:PINS[k] for k in feet},
                                 "browser_feet_xzy_cm":feet, "clearance_cm":[60,180,60]},
              "interaction": {"max_horizontal_cm":45, "max_floor_vertical_cm":20,
                              "requires_exact_active_hcl1_sources":True},
              "decorative_mesh_supplied":False, "ui_or_runtime_admitted":False}
    return {**result,"content_sha256":digest("hcl1-storage-payload",result)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in PINS:
        p.add_argument(name, type=Path)
    args = p.parse_args()
    print(encode(bind(*(getattr(args, n).read_bytes() for n in PINS))).decode())
