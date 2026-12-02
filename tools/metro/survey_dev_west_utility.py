"""Bounded feasibility screen of actual West cellar/utility candidates.

No doors are punched, no land rights or structures are assumed, and no new
excavation, tunnel geometry, heat source, or gameplay is produced.
"""
import argparse
from fractions import Fraction as F
import io
import json
from pathlib import Path
import zipfile

from export_dev_water_layer import ARCHIVE_SHA256, canonical, check, region_water, sha
from export_dev_service_sleeve import ENSEMBLE, HOME, WORK, HISTORY, EVENT, verify_commitment
from export_natural_support import support
from survey_dev_east_crossings import footprint, overlap
from verify_seam_profile import Tile, coords

CELLAR="dd6356429b38b57db5fbaf5bd021a20066ab4e176dfba966193bfaece46a0623"
PODVAL_RAW="83d0fc1238162f67fa5f318d2cfc360f8b696134dfd777f76e55ec587e89fcd9"
CUT_RAW="7243d8b584a00c558ddff76a7d5dccf64bbd6ae52f828a0c7859db7c279f1706"
HALF_WIDTH=90
HEADROOM=210
LINING=20
COVER=135
STAIR_RISE=17
STAIR_GOING=29
GAME_LANDING_DEPTH=90


def portal(row):
    return coords(row[8].split(";")[1])


def poly(row):
    return [coords(p) for p in row[7].split(";")]


def distance2(a,b):
    return sum((x-y)**2 for x,y in zip(a,b))


def rectangle(ring):
    xs,zs=zip(*ring)
    return min(xs),max(xs),min(zs),max(zs)


def hit_form(ring,y,Y,solids):
    output=[]
    for s in solids:
        lo,hi=s["y_range_cm"]
        if lo>=Y or hi<=y:
            continue
        d=s["xz_denominator"]
        if overlap(ring,[(F(x,d),F(z,d)) for x,z in s["corners_xz_numerator_cm"]]):
            output.append(s["role"])
    return sorted(set(output))


def preview(p,q,ring,tile,lots,roads,waters):
    low,high,wet,_=support(tile,ring)
    return dict(frontage_distance2_cm2=distance2(p,q),
                source_ground_extrema_cm=[str(low),str(high)],
                conservative_source_wet=wet,
                positive_standing_surface_intersection=any(overlap(ring,list(t)) for t,_,_ in waters),
                crossed_lot_ids=sorted(k for k,r in lots.items() if overlap(ring,poly(r))),
                crossed_street_ids=sorted(k for k,r in roads.items() if overlap(ring,r))),low,high


def build(raw,ensemble,podval_data,cut_data,history):
    waters,_,lineage=region_water(raw,-1,0)
    verify_commitment(ensemble,b"STRATA/a00-dev-heavy-ensemble/v1\0",ENSEMBLE)
    verify_commitment(history,b"STRATA/history/dev-lifecycle/v1\0parcel\0",HISTORY)
    check(sha(podval_data)==PODVAL_RAW and sha(cut_data)==CUT_RAW,"unverified cellar or excavation receipt")
    podval=json.loads(podval_data)
    cut=json.loads(cut_data)
    event=next(e for e in history["events"] if e["id"]==EVENT)
    check(history["parcel_id"]==HOME and event["epoch"]==3 and
          event["data"]["anchor_is_workshop_not_confirmed_heat_plant"],"unverified service-purpose event")
    check(set(podval["room_program"])=={"stair-landing","resident-storage-and-repair"} and
          podval["parcel_id"]==CELLAR and not cut["runtime_admitted"],"unexpected public route or cellar programme")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows=[s.split("\t") for s in z.read("-1_0/metro.tsv").decode().splitlines()]
        tile=Tile(z.read("-1_0/nature.bin"),rows[0])
    lots={r[2]:r for r in rows if r[0]=="L"}
    roads={r[2]:footprint(*(coords(p) for p in r[5].split(";")),int(r[4])//2) for r in rows if r[0]=="S"}
    forms=ensemble["forms"]
    src=portal(lots[CELLAR])
    floor=podval["finished_basement_y_cm"]
    cutmask=podval["terrain_cut_requirement"]["cut_mask_xz_cm"]
    xa,xb,za,zb=rectangle(cutmask)
    o=(F(xa+xb,2),F(za+zb,2))
    roof=floor+HEADROOM+LINING
    projects=[]
    for per in ("public","workshop"):
        all_targets=sorted((k for k,r in lots.items() if r[5]==per),
                           key=lambda k:(distance2(src,portal(lots[k])),k))
        nearest_planned=all_targets[0]
        dest=next(k for k in all_targets if k in forms)
        q=portal(lots[dest])
        limits=[]
        for i,lo,hi in ((0,xa,xb),(1,za,zb)):
            d=q[i]-o[i]
            if d:
                limits.append(F((hi if d>0 else lo)-o[i],d))
        t=min(limits)
        p=tuple(o[i]+(q[i]-o[i])*t for i in range(2))
        inner=tuple(o[i]+(q[i]-o[i])*F(4,5)*t for i in range(2))
        ring=footprint(inner,q,HALF_WIDTH)
        observed,lo,_=preview(src,q,ring,tile,lots,roads,waters)
        # Compare actual existing basement floor to a trial direct constant-floor gallery.
        # An alternative ramp must still have a supported exterior exit and engineering review.
        observed.update(purpose=per,nearest_planned_parcel=nearest_planned,
                        nearest_planned_frontage_distance2_cm2=distance2(src,portal(lots[nearest_planned])),
                        nearest_ensemble_parcel=dest,source_frontage_portal_xz_cm=list(src),
                        trial_wall_pierce_xz_cm=list(map(str,p)),destination_surface_portal_xz_cm=list(q),
                        cellar_floor_cm=floor,trial_roof_cm=roof,
                        min_trial_cover_cm=str(lo-roof),trial_cover_ok=lo-roof>=COVER,
                        cellar_blocking_solid_roles=hit_form(ring,floor,roof,podval["raw_development_collision_solids"]),
                        destination_and_third_party_solid_hits={k:h for k,d in sorted(forms.items())
                            if (h:=hit_form(ring,floor,roof,d["draft"]["raw_development_collision_solids"]))},
                        surface_portal_not_underground=True,physical_utility_or_transit_purpose_proven=False)
        projects.append(observed)
    # Opposed entrances share an independently modeled epoch-3 survey but the
    # sealed sleeve covers only the street's interior; neither endpoint has a descent.
    p,q=portal(lots[HOME]),portal(lots[WORK])
    check(p[0]==q[0] and p[1]>q[1] and lots[HOME][3]==lots[WORK][3],"not the opposed pair")
    x=p[0]
    a,b=45000-375,45000+375
    ring=footprint(q,p,HALF_WIDTH)
    observed,_,_=preview(p,q,ring,tile,lots,roads,waters)
    seal_ring=footprint((x,a),(x,b),HALF_WIDTH)
    low,_,wet,_=support(tile,seal_ring)
    check(not wet,"published bounded street sleeve no longer feasible")
    sleeve_roof=low.numerator//low.denominator-COVER
    finished_floor=sleeve_roof-HEADROOM-LINING
    descents=[]
    for pos,z0,k in ((p,b,HOME),(q,a,WORK)):
        ground,_=tile.ground(*pos)
        drop=ground-finished_floor
        risers=(drop+STAIR_RISE-1)//STAIR_RISE
        # optimistic lower bound: excludes top/bottom landings and wall thickness.
        run=(risers-1)*STAIR_GOING
        free=abs(pos[1]-z0)
        descents.append(dict(parcel_id=k,source_entrance_xz_cm=list(pos),natural_entrance_grade_cm=ground,
                             drop_cm=drop,minimum_riser_count=risers,minimum_going_run_cm=run,
                             available_straight_xz_run_cm=free,stair_run_deficit_before_landings_cm=max(0,run-free),
                             minimum_stair_run_with_two_game_landings_cm=run+2*GAME_LANDING_DEPTH,
                             stair_run_deficit_with_game_landings_cm=max(0,run+2*GAME_LANDING_DEPTH-free)))
    opposed=dict(observed,house_parcel=HOME,workshop_parcel=WORK,history_event_id=EVENT,
                 sealed_sleeve_floor_cm=finished_floor,descent_screens=descents,physical_heat_plant_verified=False,
                 physical_excavation_or_endpoints_admitted=False,
                 stair_policy=dict(rise_max_cm=STAIR_RISE,going_min_cm=STAIR_GOING,
                                   landing_depth_cm=GAME_LANDING_DEPTH,not_a_building_code=True))
    result=dict(schema="STRATA_DEV_WEST_UTILITY_SCREEN_V1",archive_sha256=ARCHIVE_SHA256,**lineage,
                west_ensemble_sha256=ENSEMBLE,hillside_cellar_sha256=PODVAL_RAW,exact_hillside_cut_sha256=CUT_RAW,
                modeled_tower_lifecycle_sha256=HISTORY,hillside_candidates=projects,opposed=opposed,
                diagnostic_geometry_only=True,straight_profile_only=True,groundwater_modeled=False,
                new_terrain_or_mesh_emitted=False,connection_admitted=False)
    return dict(result,content_sha256=sha(b"STRATA/West/utility-screen-dev1\0"+canonical(result)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","ensemble","podval","hillside_cut","tower_history"):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    print(canonical(build(a.archive.read_bytes(),json.loads(a.ensemble.read_bytes()),
                          a.podval.read_bytes(),a.hillside_cut.read_bytes(),
                          json.loads(a.tower_history.read_bytes()))).decode())
