"""Source-only breadth/eligibility audit; intentionally produces no rooms."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from audit_dev_one_world import ARCHIVE,ASSIGN,CARRIER,c1_height,point_on
from export_dev_causal_block import open_cluster
from export_dev_exteriors import canonical,digest
from export_dev_heavy_ensemble import open_ensemble,DEN
from export_dev_local_alignment import Source,cells,positive,swept
from export_natural_support import support
from verify_seam_approaches import require

ROSTER="188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3"
COVERAGE="1e8ac43d953737bb572f016aca65521f5561335c663a07864a24079fee3d66f6"
AGW2="deb92bef0c3562886fd14aba21af3453e0f1e7ab6de2b16a5671fc82ea593225"


def sha(s): return hashlib.sha256(s).hexdigest()


def source_frame(raw_shell):
    slab=next(s for s in raw_shell["raw_development_collision_solids"] if s["role"]=="base-slab")
    points=[tuple(Fraction(v,slab["xz_denominator"]) for v in x) for x in slab["corners_xz_numerator_cm"]]
    corners=points
    ab=tuple(b-a for a,b in zip(points[0],points[1]))
    ad=tuple(b-a for a,b in zip(points[0],points[3]))
    if sum(bool(x) for x in ab)!=1 or sum(bool(x) for x in ad)!=1 or sum(x*y for x,y in zip(ab,ad)):
        return None
    ax=0 if ab[0] else 1
    ub=1 if ab[ax]>0 else -1
    vb=1 if ad[1-ax]>0 else -1
    p=points[0]
    def inverse(xz):
        return (xz[ax]-p[ax])*ub,(xz[1-ax]-p[1-ax])*vb
    return corners,abs(ab[ax]),abs(ad[1-ax]),inverse


def entry(raw_shell,inv,w):
    H=raw_shell["decision"]["sill_cm"]
    intervals=[]
    for s in raw_shell["raw_development_collision_solids"]:
        if s["role"]!="wall" or not s["y_range_cm"][0]<=H<s["y_range_cm"][1]:continue
        p=[inv([Fraction(v,s["xz_denominator"]) for v in x]) for x in s["corners_xz_numerator_cm"]]
        u,v=zip(*p)
        if min(v)==0:
            intervals.append((min(u),max(u)))
    edge=0
    holes=[]
    for a,b in sorted(intervals):
        if a>edge:holes.append((edge,a))
        edge=max(edge,b)
    if edge<w:holes.append((edge,w))
    holes=[r for r in holes if r[1]-r[0]>=94 and r[0]>0 and r[1]<w]
    return holes


def build(raw,ar,cohort,roster,coverage,carrier,route):
    require([sha(b) for b in (raw,ar,roster,coverage.rstrip(b"\n"),carrier,route.rstrip(b"\n"))]==
            [ARCHIVE,ASSIGN,ROSTER,COVERAGE,CARRIER,AGW2],"foreign source eligibility inputs")
    rows=json.loads(roster)["parcels"]
    cold=set(json.loads(coverage)["cold_shell_parcels"])
    tiles={tuple(t["chunk"]):t for t in json.loads(carrier)["chunks"]}
    states=json.loads(route)["authored_fragments_in_visit_order"][1]["fragments"]
    target_line=states[-1]["b_xz_cm"][0]
    focus=[s for s in states if s["a_xz_cm"][0]==s["b_xz_cm"][0]==target_line]
    ev={r[2]:r for line in ar.decode().splitlines()[1:] if (r:=line.split("\t"))}
    _,_,_,load=open_ensemble(raw,ar,cohort)
    _,_,sites=open_cluster(raw,ar)
    src=Source(raw,(-1,0),(0,0))
    eligibility=[]
    for r in rows:
        id=r["parcel_id"]
        if id not in cold or r["purpose"]!="housing":continue
        shell,kind=load(id)
        require(sha(canonical(shell))==r["raw_sha256"],"foreign shell")
        site=sites[id]
        e=ev[id]
        row={"parcel_id":id,"original_shell_sha256":r["raw_sha256"],"native_assignment_id":e[1],
             "observed_era_epoch":int(e[6]),"raw_housing_capacity_added":int(e[11]),
             "native_unmet_before_allocation":int(e[9])-int(e[10]),
             "declared_resident_occupancy":None,"purpose":"housing",
             "source_tiles_required":r["required_closed_terrain_chunks"],
             "source_tile_sha256":r["source_nature_tile_sha256"],"original_frontage_id":site["street_id"],
             "original_lot_corners_xz_cm":site["ordered_corners_xz_cm"],
             "door_and_access_admission":False,"needs_new_rooms_core_and_door_sweep":True}
        f=source_frame(shell)
        if f is None:
            row["eligibility"]="angled_parcel_needs_separate_frame_solution"
        else:
            corners,w,d,inv=f
            D=shell["decision"]
            a,b=site["road_attachment_xz_cm"],site["entrance_xz_cm"]
            p=swept(a,b,60)
            lo,hi,wet,area=support(src.tiles[-1,0],p)
            covered=set(cells(p))<=set(tiles) and set(tuple(k) for k in r["required_closed_terrain_chunks"])<=set(tiles)
            crosses=any(id!=key and positive(p,q) for k in cells(p) for key,q in src.lots.get(k,()))
            aperture=entry(shell,inv,w)
            accepted=not wet and not crosses and covered and len(aperture)==1 and 1160<=w<=1650 and 740<=d<=1050
            row.update(eligibility="rectangular_layout_study_candidate" if accepted else "needs_separate_support_or_entry_proof",
                  exact_floor_count=D["levels"],shell_width_depth_cm=[str(w),str(d)],
                  reserved_witness_aperture_local_u_cm=[[str(t) for t in p] for p in aperture],
                  shell_footprint_xz_cm=[[str(x),str(z)] for x,z in corners],
                  natural_entry_120cm_dry=not wet and area>0 and not crosses and covered,
                  approach_world_xz_cm=[a,b],natural_approach_extrema_cm=[str(lo),str(hi)],
                  shell_threshold_y_cm=D["sill_cm"],native_sill_rise_cm=D["access"]["sill_above_entrance_cm"],
                  natural_source_obstructions={"wet":wet,"neighbor_lot":crosses,"missing_C1":not covered},
                  intersects_exact_736c_street_branch=any(s["original_street_id"]==site["street_id"] and
                      point_on(s["a_xz_cm"],s["b_xz_cm"],a) for s in focus))
            if covered:
                row["road_foot_xzy_cm"]=[*a,str(c1_height(a,tiles))]
        eligibility.append(row)
    winners=[]
    for f in (3,5):
        options=[r for r in eligibility if r["eligibility"]=="rectangular_layout_study_candidate" and
                 r.get("exact_floor_count")==f and r["intersects_exact_736c_street_branch"]]
        require(options,"missing proven non-stamped floor family")
        winners.append(min(options,key=lambda r:(r["native_sill_rise_cm"],r["parcel_id"])))
    out={"schema":"STRATA_A00_DEV_WEST_HOUSING_ELIGIBILITY_V1","source_roster_sha256":ROSTER,
         "source_coverage_sha256":COVERAGE,"source_connector_sha256":AGW2,"inherited_carrier_sha256":CARRIER,
         "cold_residential_count":len(eligibility),"excluded_purposes":["workshop","public"],
         "selected_for_independent_layout_study":winners,"all_cold_residential":eligibility,
         "scope":"read-only source geometry with geometric approach; no layout, historical occupancy, admitted player route, or facade edit"}
    out["content_sha256"]=digest(b"STRATA/a00-west-housing-eligibility/v1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    keys=("archive","assignments","cohort","roster","coverage","carrier","route")
    for n in keys:p.add_argument(n,type=Path)
    a=p.parse_args()
    print(canonical(build(*(getattr(a,n).read_bytes() for n in keys))).decode())
