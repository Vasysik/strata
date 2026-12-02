"""Development-only causal lifecycle overlay for the exact western AGC3 cohort."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

from audit_lot_assignments import verify
class BytesTable:
    def __init__(self, data):
        self.data = data

    def read_text(self):
        return self.data.decode()


ARCHIVE = "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
ASSIGN = "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"
INDEX = "188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3"
PAYLOAD = "STRATA_DEV_CAUSAL_LIFECYCLE_V1"
POLICY = {
    "civil_preparedness_start_epoch": 3,
    "prolonged_shortage_permille": 150,
    "contraction_permille": 500,
    "public_anchor_max_distance_cm": 10000,
    "work_anchor_max_distance_cm": 16000,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode()


def digest(domain, obj):
    return sha(b"STRATA/history/dev-lifecycle/v1\0" + domain.encode("ascii") + b"\0" + encode(obj))


def rows(data, tag):
    return [s.split("\t") for s in data.decode().splitlines() if s.startswith(tag + "\t")]


def keyed(rs, key):
    ans = {key(r): r for r in rs}
    require(len(ans) == len(rs), "duplicate source row")
    return ans


def points(s):
    return [list(map(int, p.split(","))) for p in s.split(";")]


TRACE = {
    "move_in": ("entrance_landing", "resident_key_register", "Жильцы получали ключи и расписывались в журнале заселения."),
    "production_open": ("workshop_entry", "first_shift_board", "Первая смена открыла мастерскую. В ведомости остались рабочие места и часы смен."),
    "service_open": ("civic_entrance", "hours_board", "Павильон открылся по расписанию. Табличка с часами осталась у входа."),
    "shared_service_review": ("entrance_landing", "service_inspection_notice", "При росте квартала обсуждали общую коммунальную связь. Проект не подтверждает, что трубу проложили."),
    "civil_preparedness_period": ("civic_notice_position", "drill_assembly_notice", "Учебный сбор гражданской обороны назначали у общественного павильона. Это след эпохи, а не указание на существующий бункер."),
    "space_shortage_review": ("entrance_landing", "waiting_list_excerpt", "В очереди на жильё места не хватало. Ведомость предложений сохранила идею перепланировки и надстройки."),
    "industrial_contraction": ("workshop_entry", "shorter_shift_notice", "После спада производства часть смен отменили. На доске осталось прежнее расписание."),
    "modeled_departure": ("entrance_landing", "return_of_keys", "После сокращения работ часть семей съехала. Несданные ключи отметили в журнале."),
    "reduced_service": ("civic_entrance", "revised_hours", "Обслуживание сократили. Старый график перечёркнут рядом с новым."),
    "modeled_closure": ("workshop_entry", "closure_inventory", "После завершения работы остатки внесли в опись, а вход закрыли."),
    "modeled_partial_vacancy": ("entrance_landing", "vacant_units_register", "В журнале отмечены освободившиеся квартиры. Он не означает, что весь дом опустел одновременно."),
}


def validate_graph(nodes):
    known = {}
    for n in nodes:
        body = {k: v for k, v in n.items() if k != "id"}
        require(n["id"] == digest("event", body) and n["id"] not in known, "event digest/identity")
        require(bool(n["parents"]) or (n["stage"] == 0 and n["kind"] == "lot_assignment"
                and n["provenance"] == "observed_planning_record"), "disconnected event")
        for p in n["parents"]:
            require(p in known and (known[p]["epoch"], known[p]["stage"]) < (n["epoch"], n["stage"]),
                    "missing, future or cyclic parent")
        known[n["id"]] = n
    return known


def build_sources(raw, assignments, index, policy=None, seed=0):
    """Loads only committed source inputs; callers choose an encoded model revision separately."""
    p = dict(POLICY if policy is None else policy)
    require(set(p) == set(POLICY) and all(type(x) is int and x > 0 for x in p.values()),
            "invalid policy fields")
    require(p["prolonged_shortage_permille"] <= 1000 and p["contraction_permille"] <= 1000
            and 1 <= p["civil_preparedness_start_epoch"] <= 6, "policy outside modeled bounds")
    require(type(seed) is int and 0 <= seed < 2**64, "invalid scenario seed")
    require((sha(raw), sha(assignments), sha(index)) == (ARCHIVE, ASSIGN, INDEX), "source pin mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        metro = z.read("-1_0/metro.tsv")
    valid_count = verify(BytesTable(metro), BytesTable(assignments))
    require(valid_count == 458, "unverified assignment set")
    roster = json.loads(index)
    roster = roster["parcels"] if isinstance(roster, dict) else roster
    by_id = keyed(rows(assignments, "A"), lambda r: r[2])
    ids = sorted(r["parcel_id"] for r in roster)
    require(len(set(ids)) == len(ids) == 37 and all(i in by_id for i in ids), "unknown cohort")
    lots = keyed(rows(metro, "L"), lambda r: r[2])
    street = keyed(rows(metro, "S"), lambda r: r[2])
    frames = {int(r[2]): list(map(int, r[3:])) for r in rows(metro, "F") if r[1] == "1"}
    econ = {int(r[2]): list(map(int, r[3:])) for r in rows(metro, "E") if r[1] == "1"}
    require(set(frames) == set(econ) and frames and all(by_id[i][5] == "1" for i in ids),
            "unsupported district or epoch frames")
    origin = rows(metro, "H")[0]
    source = {"archive_sha256": ARCHIVE, "assignment_sha256": ASSIGN, "cohort_sha256": INDEX,
              "planning_context": origin[2], "natural_tile_sha256": origin[8],
              "district": 1, "region": [-1, 0], "observed_assignments": valid_count}
    revision = digest("policy", {"source": source, "model": p, "seed": seed})
    return Lifecycle(ids, by_id, lots, street, frames, econ, source, p, seed, revision)


class Lifecycle:
    def __init__(self, ids, by_id, lots, street, frames, econ, source, policy, seed, revision):
        self.ids, self.by_id, self.lots, self.street = ids, by_id, lots, street
        self.frames, self.econ, self.source, self.policy, self.seed = frames, econ, source, policy, seed
        self.revision = revision
        self.cache = {}
        self.anchor = {i: points(lots[i][8])[1] for i in ids}
        self.contraction = next((e for e in sorted(econ) if e - 1 in econ
                                and econ[e - 1][2] > 0
                                and (econ[e - 1][2] - econ[e][2]) * 1000
                                >= policy["contraction_permille"] * econ[e - 1][2]), None)

    def closest(self, parcel, purpose, max_distance, at_most_epoch):
        here = self.anchor[parcel]

        def dist(i):
            return sum((a - b)**2 for a, b in zip(here, self.anchor[i]))

        same = [i for i in self.ids if i != parcel and self.by_id[i][7] == purpose
                and int(self.by_id[i][6]) <= at_most_epoch and dist(i) <= max_distance**2]
        return min(same, key=lambda i: (dist(i), i), default=None)

    def event(self, parcel, kind, epoch, stage, parents, details, observed=False):
        event = {"parcel_id": parcel, "kind": kind, "epoch": epoch, "stage": stage,
                 "provenance": "observed_planning_record" if observed else "fictional_dev_simulation",
                 "revision": self.revision, "parents": sorted({x["id"] for x in parents}),
                 "data": details}
        return {**event, "id": digest("event", event)}

    def base(self, parcel):
        r = self.by_id[parcel]
        age, use = int(r[6]), r[7]
        anchor = self.anchor[parcel]
        observed = self.event(parcel, "lot_assignment", age, 0, [], {
            "assignment_id": r[1], "street_id": r[3], "prior_street_id": r[4] or None,
            "purpose": use, "district_demand": int(r[9]), "same_use_capacity_before": int(r[10]),
            "added_source_capacity": int(r[11]), "entrance_xz_cm": anchor,
            "frontage_cm": int(r[15]), "natural_height_span_cm": [int(r[13]), int(r[14])],
        }, observed=True)
        decision = self.event(parcel, "modeled_construction", age, 2, [observed], {
            "footprint_constraint_xz_cm": points(self.lots[parcel][7]),
            "programme": {"housing": "dwellings", "public": "neighborhood_services",
                          "workshop": "work_and_storage"}[use],
            "geometry_supplied": False,
        })
        occupied = self.event(parcel, {"housing": "move_in", "workshop": "production_open",
                                      "public": "service_open"}[use], age, 3, [decision], {
            "activity": {"housing": "households", "workshop": "local_work",
                         "public": "local_services"}[use],
            "individual_people_not_simulated": True,
        })
        return observed, decision, occupied

    def load(self, parcel):
        require(parcel in self.anchor, "parcel is outside the verified cohort")
        if parcel in self.cache:
            return json.loads(self.cache[parcel])
        r = self.by_id[parcel]
        age, use = int(r[6]), r[7]
        local = list(self.base(parcel))
        dependencies = {}
        proposals = []

        def add(kind, epoch, stage, data, related=None):
            parents = [local[-1]]
            if related:
                other = self.base(related)
                for n in other:
                    dependencies[n["id"]] = n
                parents.append(other[-1])
            local.append(self.event(parcel, kind, epoch, stage, parents, data))

        def proposal(kind, epoch, related, requirement):
            proposals.append({"kind": kind, "epoch": epoch, "parcel_id": parcel,
                              "related_parcel_id": related, "cause_event_id": local[-1]["id"],
                              "source_entrance_xz_cm": self.anchor[parcel],
                              "target_entrance_xz_cm": None if related is None else self.anchor[related],
                              "requirement": requirement,
                              "status": "needs_engineering_and_clearance",
                              "geometry_supplied": False, "physics_accepted": False})

        for epoch in sorted(e for e in self.frames if e >= age):
            target, housed, capacity, jobs, public, *_ = self.frames[epoch]
            public_site = self.closest(parcel, "public", self.policy["public_anchor_max_distance_cm"], epoch)
            workshop = self.closest(parcel, "workshop", self.policy["work_anchor_max_distance_cm"], epoch)
            if (epoch == self.policy["civil_preparedness_start_epoch"]
                    and (use == "public" or (use == "housing" and public_site))):
                add("civil_preparedness_period", epoch, 4,
                    {"fictional_setting": "late_industrial_cold_war_inspired_civic_preparedness",
                     "calendar_year": None, "conceived_space": "community_assembly_notice",
                     "shelter_or_access_not_inferred": True}, public_site if use == "housing" else None)
            if (use == "housing" and epoch >= 3 and workshop
                    and not any(n["kind"] == "shared_service_review" for n in local)):
                add("shared_service_review", epoch, 5,
                    {"district_workshop_jobs_raw": jobs, "anchor_is_workshop_not_confirmed_heat_plant": True},
                    workshop)
                proposal("utility_or_covered_service_link_survey", epoch, workshop,
                         "survey load, right-of-way, compatible grades and actual heat supply before any trench")
            if (use == "housing" and target > 0
                    and (target - housed) * 1000 >= self.policy["prolonged_shortage_permille"] * target
                    and not any(n["kind"] == "space_shortage_review" for n in local)):
                add("space_shortage_review", epoch, 6, {"source_target": target, "source_housed": housed,
                    "source_capacity": capacity, "shortfall": target-housed})
                proposal("existing_building_capacity_review", epoch, None,
                         "assess retrofit/adaptive reuse, extra stair/egress and structural support before extension")
            if epoch == self.contraction:
                prev = self.econ[epoch - 1]
                cur = self.econ[epoch]
                facts = {"previous_extraction_jobs_raw": prev[2], "extraction_jobs_raw": cur[2],
                         "remaining_ore_raw": cur[5], "source_housed_still": housed}
                # District model supports the shock, not exactly which address closed.
                # Loss share keeps some mixed-use employment/residency instead of emptying every block.
                bounded_loss = max(1, min(3, (prev[2]-cur[2])*4//prev[2]))
                bucket = int(digest("exposure", [self.source["planning_context"], self.seed, parcel])[:8], 16) % 4
                if use == "workshop":
                    add("industrial_contraction", epoch, 7, facts)
                    if bucket < bounded_loss:
                        add("modeled_closure", epoch, 8, {"assumption": "regional_job_shock_exposure_bucket"})
                elif use == "housing" and bucket < bounded_loss:
                    add("modeled_departure", epoch, 7,
                        {**facts, "assumption": "local_household_turnover_not_observed"}, workshop)
                    add("modeled_partial_vacancy", epoch, 8,
                        {"assumption": "some_units_vacant", "occupied_households_remain_possible": True})
                elif use == "public":
                    add("reduced_service", epoch, 7, {**facts, "source_public_capacity_raw": public})
        all_nodes = sorted([*dependencies.values(), *local], key=lambda n: (n["epoch"], n["stage"], n["id"]))
        graph = validate_graph(all_nodes)
        require(all(p["cause_event_id"] in graph for p in proposals), "unbound construction review")
        traces = []
        for n in local:
            if n["kind"] in TRACE:
                selector, name, text = TRACE[n["kind"]]
                clue = {"kind": name, "event_id": n["id"], "parcel_id": parcel, "text_ru": text,
                        "place": {"room_role_selector": selector, "source_entrance_xz_cm": self.anchor[parcel],
                                  "resolved_in_mesh": False}}
                traces.append({**clue, "id": digest("trace", clue)})
        result = {"schema": PAYLOAD, "parcel_id": parcel, "scope":"fictional_dev_lifecycle_not_canonical",
                  "source": self.source, "revision": self.revision, "scenario_seed": self.seed,
                  "model_policy": self.policy, "events": all_nodes, "local_event_ids": [n["id"] for n in local],
                  "discoverable_traces": traces, "engineering_reviews": proposals,
                  "geometry_supplied": False, "physics_accepted": False}
        result["content_sha256"] = digest("parcel", result)
        self.cache[parcel] = encode(result)
        return result

    def summary(self):
        parcels = [self.load(i) for i in self.ids]
        all_nodes = {n["id"]: n for parcel in parcels for n in parcel["events"]}
        validate_graph(sorted(all_nodes.values(), key=lambda n: (n["epoch"], n["stage"], n["id"])))
        result = {"schema": PAYLOAD, "source": self.source, "revision": self.revision,
                  "parcels": [x["parcel_id"] for x in parcels], "unique_events": len(all_nodes),
                  "bound_traces": sum(len(x["discoverable_traces"]) for x in parcels),
                  "engineering_reviews": sum(len(x["engineering_reviews"]) for x in parcels),
                  "parcel_hashes": {x["parcel_id"]: x["content_sha256"] for x in parcels}}
        return {**result, "content_sha256": digest("cohort", result)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "assignments", "index"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--parcel", help="exact source parcel, otherwise emit cohort summary")
    parser.add_argument("--seed", type=int, default=0, help="fictional outcome scenario seed")
    args = parser.parse_args()
    worlds = build_sources(*(f.read_bytes() for f in (args.archive, args.assignments, args.index)), seed=args.seed)
    print(encode(worlds.load(args.parcel) if args.parcel else worlds.summary()).decode())


if __name__ == "__main__":
    main()
