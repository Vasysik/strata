"""Bind one causal trace to the existing, independently walked AGC3 tower slab."""
import argparse
import json
from pathlib import Path

from export_dev_site_lifecycle import build_sources, digest, encode, require, sha


RAW = "2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14"
PARCEL = "6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f"
DECISION = "fca8cd9f87d300d361a97da2d422e81f36077cc35a6eebf414c1537a5ac7c54e"
TRACE = "5813928e88aba395c03e8f7930bae1608ccd9b52d792dca50351fbaa520bcd0f"
DEN = 1000000
APARTMENT_RAW = "be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2"


def cross(a, b, p):
    return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])


def contains(poly, p):
    edges = [cross(a, b, p) for a, b in zip(poly, poly[1:] + poly[:1])]
    return min(edges) >= 0 or max(edges) <= 0


def intersects(poly, box):
    for p in (poly, box):
        for a,b in zip(p,p[1:]+p[:1]):
            nx, nz = a[1]-b[1], b[0]-a[0]
            vals = [[x*nx+z*nz for x,z in shape] for shape in (poly,box)]
            if max(vals[0]) <= min(vals[1]) or max(vals[1]) <= min(vals[0]):
                return False
    return True


def bind(world, exact_building, apartment_overlay=None):
    require(sha(exact_building) == RAW, "unverified tower bytes")
    shape = json.loads(exact_building)
    lifecycle = world.load(PARCEL)
    d = shape["decision"]
    require(shape["parcel_id"] == PARCEL and d["decision_id"] == DECISION
            and d["source_nature_sha256"] == lifecycle["source"]["natural_tile_sha256"]
            and d["assignment_id"] == world.by_id[PARCEL][1]
            and d["xz_denominator"] == DEN, "inconsistent geometry lineage")
    trace = [t for t in lifecycle["discoverable_traces"] if t["id"] == TRACE]
    require(len(trace) == 1 and trace[0]["place"]["room_role_selector"] == "entrance_landing",
            "canonical dev trace not available in this lifecycle revision")
    spot = [p for p in d["proposed_walk_waypoints_xz_numerator_y_cm"] if p[3] == "ground-landing"]
    require(len(spot) == 1, "invalid route spot")
    x,z,y,_ = spot[0]
    margin = 30*DEN
    box = [[x+dx,z+dz] for dx,dz in [(-margin,-margin),(margin,-margin),(margin,margin),(-margin,margin)]]
    floor = []
    for i, solid in enumerate(shape["raw_development_collision_solids"]):
        require(solid["xz_denominator"] == DEN, "invalid solid denominator")
        corners = solid["corners_xz_numerator_cm"]
        lo, hi = solid["y_range_cm"]
        if hi == y and solid["role"] == "supported-slab" and all(contains(corners,p) for p in box):
            floor.append(i)
        if lo < y+180 and y < hi:
            require(not intersects(corners, box), "blocked observation trigger")
    require(len(floor) == 1, "observation trigger has no unique verified support")
    location = {"parcel_id": PARCEL, "geometry_sha256": RAW, "solid_index": floor[0],
                "anchor": {"xz_numerator_cm":[x,z], "xz_denominator": DEN, "floor_y_cm":y}}
    spot_id = digest("landing-location", location)
    out = {
        "schema":"STRATA_DEV_TRACE_PLACEMENT_V1", "scope":"geometry_bound_candidate_no_world_write",
        "location": {**location,"id":spot_id},
        "source_decision_id": DECISION, "source_nature_sha256": d["source_nature_sha256"],
        "lifecycle_sha256": lifecycle["content_sha256"], "trace": trace[0],
        "interaction": {"kind":"observe_from_landing", "max_horizontal_cm":80,
                        "max_floor_vertical_cm":25, "needs_active_matching_renderer_and_physics":True},
        "clearance_cm":[60,180,60], "validated_support":True,
        "decorative_mesh_supplied":False, "ui_or_runtime_admitted":False,
    }
    if apartment_overlay is not None:
        require(sha(apartment_overlay) == APARTMENT_RAW, "unverified apartment overlay bytes")
        apartment = json.loads(apartment_overlay)
        require(apartment["parcel_id"] == PARCEL and apartment["base_raw_sha256"] == RAW
                and apartment["base_decision_id"] == DECISION
                and apartment["source_nature_sha256"] == d["source_nature_sha256"]
                and apartment["source_assignment_id"] == d["assignment_id"]
                and apartment["entry_landing_anchor_xzy_numerator_cm"] == [x,z,y],
                "apartment overlay lineage")
        rooms = [r for r in apartment["rooms"] if r["room_id"] == "floor-0-common-landing"]
        require(len(rooms) == 1 and rooms[0]["floor"] == 0, "missing actual entrance room")
        solids = list(apartment["static_overlay"]["raw_development_collision_solids"])
        for portal in apartment["portals"]:
            for state in ("open","closed"):
                solids.extend(portal["state_payloads"][state]["raw_development_collision_solids"])
        for solid in solids:
            require(solid["xz_denominator"] == DEN, "invalid interior solid denominator")
            lo,hi = solid["y_range_cm"]
            if lo < y+180 and y < hi:
                require(not intersects(solid["corners_xz_numerator_cm"],box),
                        "apartment overlay obstructs observation trigger")
        out["apartment_geometry"] = {
            "raw_sha256": APARTMENT_RAW, "room_id": rooms[0]["room_id"],
            "room_floor": 0, "clear_in_all_door_states_at_anchor": True,
            "requires_matching_active_overlay": True,
        }
    out["content_sha256"] = digest("trace-placement", out)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","index","building"):
        p.add_argument(n,type=Path)
    p.add_argument("--apartment-overlay", type=Path)
    o=p.parse_args()
    w=build_sources(o.archive.read_bytes(),o.assignments.read_bytes(),o.index.read_bytes())
    print(encode(bind(w,o.building.read_bytes(), None if o.apartment_overlay is None
                      else o.apartment_overlay.read_bytes())).decode())
