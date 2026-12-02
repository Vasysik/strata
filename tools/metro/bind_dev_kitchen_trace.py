"""Bind a dev household service note to the actual 00A kitchen worktop."""
import argparse
import json
from pathlib import Path

from bind_dev_landing_trace import DEN, PARCEL, RAW, bind as bind_landing, contains, intersects
from export_dev_site_lifecycle import build_sources, digest, encode, require, sha


OVERLAY = "be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2"
KITCHEN = "00A-kitchen"
FIXTURE_INDEX = 17
DESTINATION = [-97000000000, 46985500000, 76637]
DOORS = ["55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce",
         "da185ffbcc7f7c8578e474bdcdd6ab58c87109c5778da29b74f2a75a947ee92c"]


def one(rows, test, reason):
    matches = [r for r in rows if test(r)]
    require(len(matches) == 1, reason)
    return matches[0]


def validate_route(points, solids, portals):
    """Continuous axis-aligned 60×180×60 cm sweep, not waypoint sampling."""
    blocked = []
    support_indices = []
    for a, b in zip(points, points[1:]):
        x, z, y = a
        xx, zz, yy = b
        require(y == yy and ((x == xx) != (z == zz)), "not a nonzero flat axis route")
        m = 30 * DEN
        l, r = min(x, xx)-m, max(x, xx)+m
        f, h = min(z, zz)-m, max(z, zz)+m
        box = [[l,f],[r,f],[r,h],[l,h]]

        def hits(s):
            require(s["xz_denominator"] == DEN, "unexpected extrusion denominator")
            lo, hi = s["y_range_cm"]
            return lo < y+180 and y < hi and intersects(s["corners_xz_numerator_cm"], box)

        require(not any(hits(s) for s in solids), "obstructed fixed route")
        subset = [i for i, s in enumerate(solids)
                  if s["role"] == "supported-slab" and s["y_range_cm"][1] == y
                  and all(contains(s["corners_xz_numerator_cm"], q) for q in box)]
        require(len(subset) == 1, "no unique contiguous route support")
        support_indices.append(subset[0])
        groups = []
        for door in portals:
            states = door["state_payloads"]
            require(set(states) == {"open", "closed"}, "door state proof missing")
            require(not any(hits(s) for s in states["open"]["raw_development_collision_solids"]),
                    "open leaf obstructs route")
            if any(hits(s) for s in states["closed"]["raw_development_collision_solids"]):
                groups.append(door["door_id"])
        require(len(groups) <= 1, "multiple blocking doors in one segment")
        blocked.extend(groups)
    require(blocked == DOORS, "ordered accessibility of both actual doors not demonstrated")
    return support_indices


def service_story(lifecycle):
    events = lifecycle["events"]
    def local(kind):
        return one(events, lambda e: e["parcel_id"] == PARCEL and e["kind"] == kind
                   and e["provenance"] == "fictional_dev_simulation", "modeled cause unavailable")
    move_in = local("move_in")
    review = local("shared_service_review")
    community = local("civil_preparedness_period")
    survey = one(lifecycle["engineering_reviews"],
                 lambda r: r["cause_event_id"] == review["id"]
                 and r["kind"] == "utility_or_covered_service_link_survey"
                 and r["status"] == "needs_engineering_and_clearance"
                 and r["geometry_supplied"] is False and r["physics_accepted"] is False,
                 "unqualified workshop survey")
    workshop = one(events, lambda e: e["parcel_id"] == survey["related_parcel_id"]
                   and e["kind"] == "production_open" and e["id"] in review["parents"],
                   "missing related workshop purpose")
    civic = one(events, lambda e: e["parcel_id"] != PARCEL and e["kind"] == "service_open"
                and e["id"] in community["parents"], "missing related civic purpose")
    require(review["data"]["anchor_is_workshop_not_confirmed_heat_plant"] is True
            and community["data"]["calendar_year"] is None
            and community["data"]["shelter_or_access_not_inferred"] is True,
            "unsupported infrastructure or chronology")
    return {
        "kind": "household_service_notice",
        "model_provenance": "fictional_dev_simulation",
        "epoch": max(move_in["epoch"], review["epoch"], community["epoch"]),
        "cause_event_ids": [move_in["id"], review["id"], community["id"]],
        "text_ru": ("При перебоях воды жильцам предлагали сначала сообщить в домовую службу. "
                    "Для коммунальной связи с мастерской пока предложили лишь обследование. "
                    "У общественного павильона назначали учебный сбор."),
        "relations": [
            {"parcel_id": workshop["parcel_id"], "event_id": workshop["id"],
             "status": "survey_only_no_confirmed_pipe_or_heat_source"},
            {"parcel_id": civic["parcel_id"], "event_id": civic["id"],
             "status": "modeled_civic_assembly_no_shelter_or_link_inferred"},
        ],
    }


def bind_kitchen(world, raw_building, raw_overlay):
    landing = bind_landing(world, raw_building)
    require(sha(raw_overlay) == OVERLAY, "unverified apartment overlay bytes")
    shape, overlay = json.loads(raw_building), json.loads(raw_overlay)
    source = shape["decision"]
    lifecycle = world.load(PARCEL)
    require(overlay["parcel_id"] == PARCEL and overlay["base_raw_sha256"] == RAW
            and overlay["base_decision_id"] == source["decision_id"]
            and overlay["source_assignment_id"] == source["assignment_id"]
            and overlay["source_epoch"] == int(world.by_id[PARCEL][6])
            and overlay["source_nature_sha256"] == source["source_nature_sha256"],
            "inconsistent apartment lineage")
    apt = one(overlay["apartments"], lambda r: r["apartment_id"] == "00A" and r["floor"] == 0
              and KITCHEN in r["rooms"], "actual 00A unavailable")
    one(overlay["rooms"], lambda r: r["room_id"] == KITCHEN and r["floor"] == 0
        and r["use"] == "kitchen" and r["utility_stack"] == "A-service-riser", "no service kitchen")
    one(overlay["fixtures"], lambda f: f["room_id"] == KITCHEN
        and f["purpose"] == "sink-and-worktop", "no kitchen worktop")
    one(overlay["portals"], lambda p: p["door_id"] == DOORS[0]
        and (p["from"], p["to"]) == (apt["entrance_from"], "00A-hall"), "not 00A entry")
    one(overlay["portals"], lambda p: p["door_id"] == DOORS[1]
        and (p["from"], p["to"]) == ("00A-hall", KITCHEN), "not kitchen entry")

    entry, kitchen = apt["entry_waypoints"], apt["room_waypoints"][KITCHEN]
    base = landing["location"]["anchor"]
    require(entry[0] == [*base["xz_numerator_cm"], base["floor_y_cm"]]
            and entry[-1] == kitchen[0], "kitchen not attached to verified landing")
    points = entry + kitchen[1:] + [DESTINATION]
    static = overlay["static_overlay"]["raw_development_collision_solids"]
    fixture = static[FIXTURE_INDEX]
    x, z, y = DESTINATION
    corners = fixture["corners_xz_numerator_cm"]
    edge = sorted(k[1] for k in corners if k[0] == max(p[0] for p in corners))
    gap = x-max(p[0] for p in corners)
    require(fixture["role"] == "sink-and-worktop" and fixture["y_range_cm"][0] == y
            and len(edge) == 2 and edge[0] < z < edge[1] and 30*DEN < gap <= 60*DEN,
            "worktop not reachable within clear standing volume")
    support = validate_route(points, shape["raw_development_collision_solids"] + static,
                             overlay["portals"])
    trace = service_story(lifecycle)
    location = {"parcel_id": PARCEL, "room_id": KITCHEN,
                "assignment_id": source["assignment_id"], "geometry_sha256": RAW,
                "overlay_sha256": OVERLAY, "fixture_overlay_solid_index": FIXTURE_INDEX,
                "fixture_solid_sha256": digest("kitchen-fixture-solid", fixture),
                "anchor": {"xz_numerator_cm": [x,z], "xz_denominator": DEN, "floor_y_cm": y}}
    out = {
        "schema": "STRATA_DEV_FUNCTIONAL_ROOM_TRACE_V1",
        "scope": "geometry_bound_candidate_no_world_write",
        "source_decision_id": source["decision_id"], "lifecycle_sha256": lifecycle["content_sha256"],
        "location": {**location, "id": digest("kitchen-location", location)},
        "trace": {**trace, "id": digest("kitchen-trace", [PARCEL, KITCHEN, trace])},
        "route": {"waypoints_xzy_numerator_cm": points, "requires_open_portals": DOORS,
                  "segment_support_solid_indices": support, "clearance_cm": [60,180,60]},
        "interaction": {"max_horizontal_cm": 50, "max_floor_vertical_cm": 25,
                        "needs_active_matching_renderer_and_physics": True,
                        "needs_a07_route_acceptance": True},
        "decorative_mesh_supplied": False, "ui_or_runtime_admitted": False,
    }
    out["content_sha256"] = digest("functional-room-trace", out)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "assignments", "index", "building", "overlay"):
        p.add_argument(name, type=Path)
    o = p.parse_args()
    w = build_sources(o.archive.read_bytes(), o.assignments.read_bytes(), o.index.read_bytes())
    print(encode(bind_kitchen(w, o.building.read_bytes(), o.overlay.read_bytes())).decode())
