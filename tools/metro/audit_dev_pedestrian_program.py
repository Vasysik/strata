#!/usr/bin/env python3
"""Actual-source audit; generic use/capacity does not attest a pedestrian trip."""
import hashlib
import json
import sys
import zipfile
from collections import Counter
from fractions import Fraction
from io import BytesIO
from pathlib import Path

PINS=[
 "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17",
 "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63",
 "c7294995178b98ae18de7911ba391832b827b9c7849e88cd1c8978b59c90963b",
]
METRO_PIN="5b6b970241b4eb082e6ca44c848d4464acda678a003d485c9af26d6ee8ad39f4"
ROAD="8b7844b530a0f2088763c43f5581e75cb617b9f3401427c195f819f77fd5f4e9"
LOTS=["68cd6c29e342b16d00a65856b47db712318ee1904a26c71803cf5802064abc16",
      "f9b33a654f3621d5cdf68c770fb1389bb7567dbfb6562a9b99f0aea1383a0451"]
COLUMN_COUNTS={"H":9,"G":3,"C":7,"E":11,"D":3,"F":10,"S":6,"L":9,"R":6,"X":4,"P":6,"Q":3,"M":11}

def sha(x): return hashlib.sha256(x).hexdigest()

def demand(ok,reason):
    if not ok: raise ValueError(reason)

def only(records):
    rows=list(records)
    demand(len(rows)==1,"source-row-not-unique")
    return rows[0]

def points(s): return [tuple(map(int,p.split(","))) for p in s.split(";")]

def orthogonal_length(points):
    for (a,b),(x,y) in zip(points,points[1:]):
        demand(a==x or b==y,"non-orthogonal-source-screen")
    return sum(abs(a-x)+abs(b-y) for (a,b),(x,y) in zip(points,points[1:]))

def receipt(archive,assignments,survey):
    for i,b in enumerate((archive,assignments,survey)):
        demand(sha(b)==PINS[i],f"raw-source-authentication-{i}")
    with zipfile.ZipFile(BytesIO(archive)) as z:
        native=z.read("-1_0/metro.tsv")
    demand(sha(native)==METRO_PIN,"metro-authentication")
    rows=[s.split("\t") for s in native.decode().splitlines()]
    counts=Counter(r[0] for r in rows)
    demand(all(len(r)==COLUMN_COUNTS.get(r[0]) for r in rows),"different-schema-review-required")
    h=only(r for r in rows if r[0]=="H")
    city=json.loads(survey)
    demand(city["source_context"]==h[2] and city["metro_sha256"]==METRO_PIN and
           city["nature_sha256"]==h[8] and city["source_archive_sha256"]==PINS[0] and
           city["assignment_sha256"]==PINS[1] and city["region"]==[-1,0],
           "cross-source-provenance")
    case=only(s for s in city["survey"] if s["original_street_id"]==ROAD)
    road=only(r for r in rows if r[0]=="S" and r[2]==ROAD)
    lots=[only(r for r in rows if r[0]=="L" and r[2]==p) for p in LOTS]
    aa=[r.split("\t") for r in assignments.decode().splitlines()]
    a0=only(r for r in aa if r[0]=="H")
    demand(a0[1]==h[2] and a0[-1]=="LOT_ASSIGNMENT_DEV1","assignment-schema-provenance")
    a=[only(r for r in aa if r[0]=="A" and r[2]==p) for p in LOTS]
    demand(road[1]=="1" and road[3:5]==["3","800"] and
           points(road[5])==list(map(tuple,case["original_street_endpoints_xz_cm"])),
           "road-source-provenance")
    portals=[points(l[8])[1] for l in lots]
    claimed=case["real_public_src_endpoints"]
    for i,(l,k,p,c) in enumerate(zip(lots,a,portals,claimed)):
        demand(l[1]==road[1] and l[3:7]==[ROAD,"3","public","60"] and
               k[3]==ROAD and k[5:10]==["1","3","public","6516","1629"] and k[11]=="60" and
               l[2]==c["parcel_id"] and k[1]==c["assignment_id"] and c["epoch"]==3 and
               c["raw_capacity"]==60 and tuple(c["native_entry_xz_cm"])==p and
               1629-int(k[10])==c["unmet_before_native_allocation"],"lot-assignment-provenance")
    e=only(r for r in rows if r[:3]==["E","1","3"])
    f=only(r for r in rows if r[:3]==["F","1","3"])
    fy=list(map(int,f[3:]))
    demand(fy[0]//4==1629,"unexpected-town-public-demand-quota")
    ag=case["at_grade_comparison"]; floor=case["potential_turned_space"]
    direct=orthogonal_length(portals)
    align=list(map(tuple,floor["reserved_floor_alignment_xz_cm"]))
    demand(ag["natural_120cm_window_clear"] and [align[0],align[-1]]==portals,"compare-unequal-endpoints")
    under=orthogonal_length(align)
    endpoint_y=[c["source_ground_cm"] for c in claimed]
    drop=[y-floor["bottom_y_cm"] for y in endpoint_y]
    demand(under>direct and min(drop)>0 and case["straight_screen"]["fits"] is False
           and case["proven_walkable"] is False and floor["actual_cut_or_roof_generated"] is False,
           "changed-geometric-counterfactual-review-required")
    return {"schema":"STRATA_DEV_PUBLIC_CROSSING_PROGRAM_PROVENANCE_V1",
      "source":{"pins":PINS,"metro_sha256":METRO_PIN,"planning_context":h[2],"nature_commitment":h[8],
         "native_record_counts":dict(sorted(counts.items())),"public_capacity_target_scope":"townwide capacity target, population_target//4; not trips"},
      "candidate":{"parcels":LOTS,"assignments":[k[1] for k in a],"road":ROAD,"town":1,"epoch":3,
         "source_purposes":[l[5] for l in lots],"timestep_frame":dict(zip(
         ["population_target","housed","housing_capacity","workshop_jobs","public_capacity","streets","lots"],fy)),
         "economy_forecast_aggregate":dict(zip(["food_support","farm_jobs","extraction_jobs","service_jobs",
               "extracted","ore_remaining","unconstrained_people","demand"],map(int,e[3:]))),
         "pair_capacity_added":[int(k[11]) for k in a],"pair_unmet_before":[1629-int(k[10]) for k in a]},
      "counterfactual":{"same_lot_mouths_xz_cm":portals,"grade_native_dry_surface_only":True,
         "grade_plan_cm":direct,"grade_endpoint_y_cm":endpoint_y,"grade_endpoint_mean_permille":str(Fraction(abs(endpoint_y[0]-endpoint_y[1])*1000,direct)),
         "grade_ground_extrema_cm":ag["source_at_grade_extrema_cm"],
         "underpass_reserved_plan_only_cm":under,"extra_horizontal_cm":under-direct,
         "underpass_extra_down_then_up_cm":drop,"underpass_screen_step_counts":floor["step_counts"],
         "at_grade_traffic_accessibility_or_playability_proven":False,"underpass_constructed_or_authorized":False},
      "decision":{"status":"BLOCKED_NO_ATTESTED_CROSSING_NEED",
         "missing":["settled-parcel-public-program-with-active-portal",
                    "epoch-matched-directed-trip-demand-or-quantified-conflict-for-this-road",
                    "at-grade-traffic-delay-crossing-safety-and-accessibility-comparison",
                    "fictional-terrain-roof-portal-utilities-water-admission"],
         "programs_assigned":0,"trips_inferred":0,"tunnels_admitted":0}}

def main(argv):
    check=argv[-1:]==["--verify-tamper"]
    if check:argv=argv[:-1]
    if len(argv)!=3:raise SystemExit("usage: audit_dev_pedestrian_program.py SOURCE47.zip WEST_ASSIGNMENTS.tsv CITY_SURVEY.json [--verify-tamper]")
    inputs=[Path(p).read_bytes() for p in argv]
    out=receipt(*inputs)
    if check:
        for i in range(len(inputs)):
            bad=inputs.copy();bad[i]+=b" "
            try:receipt(*bad)
            except ValueError as ex:demand(str(ex)==f"raw-source-authentication-{i}","wrong-tamper-result")
            else:raise ValueError("tamper-accepted")
        print("PASS three raw-byte source tamper refusals",file=sys.stderr)
    print(json.dumps(out,sort_keys=True,separators=(",",":")))

if __name__=="__main__":main(sys.argv[1:])
