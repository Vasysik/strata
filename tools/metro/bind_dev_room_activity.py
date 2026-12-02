"""Generate optional non-solid household activity inspections for genuine 00A rooms."""
import argparse
import json
from pathlib import Path

from bind_dev_landing_trace import DEN, PARCEL, RAW, bind as bind_landing, contains, intersects
from export_dev_site_lifecycle import build_sources, digest, encode, require, sha

OVERLAY = "be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2"
RULES = {
    # Inspections are affordance rules tied to a prior modeled activity, not assets spawned from a prop catalog.
    "living": ("storage-cupboard", "repair_and_reuse",
               "В шкафу вперемешку лежали обрезки ткани и пуговицы от старой одежды."),
    "bedroom": ("bed-platform", "sleep_and_linen_rotation",
                "На краю кровати осталась аккуратно сложенная простыня со штопаным углом."),
}


def one(rows, label):
    values = list(rows)
    require(len(values) == 1, "expected unique " + label)
    return values[0]


def clear_path(points, solids, portals, required):
    closed = []
    support = []
    for (x,z,y),(u,v,w) in zip(points, points[1:]):
        require(y == w and ((x == u) != (z == v)), "invalid activity route segment")
        m = 30*DEN
        l,r = min(x,u)-m,max(x,u)+m
        t,b = min(z,v)-m,max(z,v)+m
        box = [[l,t],[r,t],[r,b],[l,b]]

        def hit(s):
            require(s["xz_denominator"] == DEN, "unsupported geometry denominator")
            lo,hi = s["y_range_cm"]
            return lo < y+180 and y < hi and intersects(s["corners_xz_numerator_cm"],box)

        require(not any(hit(s) for s in solids), "fixed activity route obstruction")
        support.append(one((i for i,s in enumerate(solids)
                           if s["role"] == "supported-slab" and s["y_range_cm"][1] == y
                           and all(contains(s["corners_xz_numerator_cm"],k) for k in box)),
                           "route support"))
        for portal in portals:
            leaves = portal["state_payloads"]
            require(not any(hit(s) for s in leaves["open"]["raw_development_collision_solids"]),
                    "open leaf blocks activity route")
            if any(hit(s) for s in leaves["closed"]["raw_development_collision_solids"]):
                closed.append(portal["door_id"])
    require(closed == required, "closed doors do not match exact ordered access chain")
    return support


def generate(world, base_raw, overlay_raw):
    require(sha(base_raw) == RAW and sha(overlay_raw) == OVERLAY, "unverified room geometry")
    landing = bind_landing(world, base_raw)
    base,overlay = json.loads(base_raw), json.loads(overlay_raw)
    decision = base["decision"]
    require(overlay["parcel_id"] == PARCEL and overlay["base_raw_sha256"] == RAW
            and overlay["base_decision_id"] == decision["decision_id"]
            and overlay["source_assignment_id"] == decision["assignment_id"]
            and overlay["source_nature_sha256"] == decision["source_nature_sha256"],
            "room plans not derived from this housing assignment")
    history = world.load(PARCEL)
    assignment = one((e for e in history["events"] if e["parcel_id"] == PARCEL
                     and e["kind"] == "lot_assignment"
                     and e["provenance"] == "observed_planning_record"), "observed housing assignment")
    require(assignment["data"]["purpose"] == "housing"
            and assignment["data"]["assignment_id"] == decision["assignment_id"]
            and assignment["epoch"] == overlay["source_epoch"], "not epoch-bound housing")
    move_in = one((e for e in history["events"] if e["parcel_id"] == PARCEL
                  and e["kind"] == "move_in" and e["epoch"] == assignment["epoch"]
                  and e["provenance"] == "fictional_dev_simulation"
                  and e["data"]["individual_people_not_simulated"]), "fictional move-in")
    apt = one((a for a in overlay["apartments"] if a["apartment_id"] == "00A"
               and a["floor"] == 0), "ground apartment 00A")
    portals = overlay["portals"]
    entry = one((p for p in portals if p["from"] == apt["entrance_from"]
                 and p["to"] == "00A-hall"), "apartment portal")
    anchor = landing["location"]["anchor"]
    require(apt["entry_waypoints"][0] == [*anchor["xz_numerator_cm"],anchor["floor_y_cm"]],
            "detached apartment route")
    static = overlay["static_overlay"]["raw_development_collision_solids"]
    solids = base["raw_development_collision_solids"]+static
    cues = []
    for r in sorted(overlay["rooms"],key=lambda r:r["room_id"]):
        rid,use = r["room_id"],r["use"]
        if rid not in apt["rooms"] or use not in RULES:
            continue
        fixture_role,activity,text = RULES[use]
        fixture_meta = [f for f in overlay["fixtures"]
                        if (f["room_id"],f["purpose"]) == (rid,fixture_role)]
        if len(fixture_meta) != 1:
            continue
        trigger = apt["room_waypoints"][rid]
        require(trigger[0] == apt["entry_waypoints"][-1], "detached functional room")
        x,z,y = trigger[-1]
        geometric = []
        # Attach to the reachable east edge of the real furnishing. In the case
        # of branches with other room contracts, fail closed instead of guessing.
        for i,s in enumerate(static):
            if s["role"] != fixture_role or s["y_range_cm"][0] != y:
                continue
            corners = s["corners_xz_numerator_cm"]
            edge = max(k[0] for k in corners)
            edge_z = [k[1] for k in corners if k[0] == edge]
            if len(edge_z) == 2 and min(edge_z) < z < max(edge_z) and 35*DEN < x-edge <= 400*DEN:
                geometric.append((i,s,edge))
        if len(geometric) != 1:
            continue
        idx,solid,edge = geometric[0]
        dest = [edge+35*DEN,z,y]
        leaf = one((p for p in portals if (p["from"],p["to"]) == ("00A-hall",rid)), "room portal")
        doors = [entry["door_id"],leaf["door_id"]]
        points = apt["entry_waypoints"]+trigger[1:]+[dest]
        support = clear_path(points,solids,portals,doors)
        location = {"parcel_id":PARCEL,"room_id":rid,"fixture_overlay_index":idx,
                    "fixture_solid_sha256":digest("occupancy-fixture",solid),
                    "anchor_xzy_numerator_cm":dest,"xz_denominator":DEN}
        cue = {"location":location,"synthetic_activity":activity,"provenance":"fictional_dev_simulation",
               "cause_event_ids":[assignment["id"],move_in["id"]],
               "scope":"modeled prior household use, not documented residents",
               "era":{"source_epoch":assignment["epoch"],"calendar_year":None},
               "inspect":{"input":"interact","text_ru":text,"consumable":False,"persistent_write":False,
                          "requires_same_room_residency":True,"discover_from_other_rooms":False,
                          "max_horizontal_cm":45,"max_floor_vertical_cm":20},
               "route":{"support_indices":support,"points_xzy_numerator_cm":points,
                        "requires_open_portals":doors,"clearance_cm":[60,180,60]},
               "adds_collision":False,"adds_mesh":False}
        cues.append({**cue,"id":digest("occupancy-room-cue",cue)})
    result = {"schema":"STRATA_DEV_OCCUPANCY_INSPECTIONS_V1","overlay_sha256":OVERLAY,
              "base_sha256":RAW,"assignment_id":decision["assignment_id"],
              "lifecycle_sha256":history["content_sha256"],"cues":cues,
              "runtime_requires_exact_active_render_physics_and_room_route":True,
              "ui_or_runtime_admitted":False}
    return {**result,"content_sha256":digest("occupancy-inspections",result)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","index","building","overlay"):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    w=build_sources(a.archive.read_bytes(),a.assignments.read_bytes(),a.index.read_bytes())
    print(encode(generate(w,a.building.read_bytes(),a.overlay.read_bytes())).decode())
