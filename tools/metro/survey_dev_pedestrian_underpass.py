"""Source-only fictional pedestrian-subway feasibility, separate from utility sleeve."""
import argparse
from collections import defaultdict,Counter
from fractions import Fraction
import hashlib
from pathlib import Path
import math

from export_dev_adjacent_source import World
from export_dev_exteriors import BytesTable,canonical,digest
from export_dev_local_alignment import positive
from export_natural_support import support
from audit_lot_assignments import verify
from verify_seam_approaches import parse,require
from verify_seam_profile import coords

ASSIGN="941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"
LIMITS={"clear_inner_width_cm":180,"headroom_cm":210,"roof_lining_cm":20,"cover_below_original_road_cm":135,
        "max_rise_cm":17,"min_tread_cm":29,"side_lining_each_cm":20,
        "outer_reserved_width_cm":220,"level_landing_clear_square_cm":180,"combined_centerline_landing_allowance_cm":180,"min_meaningful_lip_difference_cm":100}
SLEEVE_SOURCE="1708086dff7b12dac2742b403140db79e84f4211"


def sha(p):return hashlib.sha256(p).hexdigest()


def rect(a,b,c,d):
    return [(a,b),(c,b),(c,d),(a,d)]


def bbox(p):
    x,z=zip(*p);return min(x),min(z),max(x),max(z)


def intersects(A,B):
    return min(A[2],B[2])>max(A[0],B[0]) and min(A[3],B[3])>max(A[1],B[1])


def feet(tile,p):
    y,w=tile.ground(*p)
    return y,w


def stairs(rise):
    return math.ceil(Fraction(rise,LIMITS["max_rise_cm"]))*LIMITS["min_tread_cm"]


def support_case(tile,rings,lots,road):
    grounds=[]
    for ring in rings:
        lo,hi,wet,area=support(tile,ring)
        if wet or not area:return None,"wet_or_incomplete_original_terrain"
        if any(intersects(bbox(ring),bounds) and positive(ring,p) for _,bounds,p in lots):
            return None,"would_cut_authored_lot_or_block_entrance"
        grounds.append((lo,hi))
    return grounds,None


def survey(raw,assignments):
    require(sha(assignments)==ASSIGN,"wrong original west assignment ledger")
    world=World(raw)
    tile,context,plan,streets,_,_,_=world.region(-1,0)
    tb=world.archive.read("-1_0/metro.tsv")
    verify(BytesTable(tb),BytesTable(assignments))
    rows=parse(tb)[4]
    ev={r[2]:r for line in assignments.decode().splitlines()[1:] if (r:=line.split("\t"))}
    groups=defaultdict(list)
    lots=[]
    for a in rows["L"]:
        ring=list(map(coords,a[7].split(";")))
        lots.append((a[2],bbox(ring),ring))
        if a[5]=="public":groups[a[3]].append(a)
    report=[]
    for id,ps in sorted(groups.items()):
        if len(ps)!=2:continue
        r=streets[id]
        W=int(r[4])
        a,b=map(coords,r[5].split(";"))
        d=tuple(y-x for x,y in zip(a,b))
        mouths=[list(map(coords,p[8].split(";"))) for p in ps]
        if mouths[0][0]!=mouths[1][0]:continue
        o=mouths[0][0]
        u,v=(p[1] for p in mouths)
        if tuple((x+y)//2 for x,y in zip(u,v))!=o and any(abs(x+y-2*z)>1 for x,y,z in zip(u,v,o)):
            continue
        evs=[ev[p[2]] for p in ps]
        floor=[feet(tile,p) for p in (u,v)]
        h,H=floor[0][0],floor[1][0]
        rel=abs(h-H)
        item={"real_public_src_endpoints":[{"parcel_id":p[2],"assignment_id":e[1],"epoch":int(e[6]),
                 "raw_capacity":int(e[11]),"unmet_before_native_allocation":int(e[9])-int(e[10]),
                 "native_entry_xz_cm":pt,"source_ground_cm":floor[i][0]}
                 for i,(p,e,pt) in enumerate(zip(ps,evs,(u,v)))],
              "original_street_id":id,"original_street_endpoints_xz_cm":[a,b],"width_cm":W,
              "native_end_height_difference_cm":rel,"existing_land_connection":"same authored road at-grade; not a new pedestrian/traffic certificate",
              "proven_walkable":False,"tunnel_admission":"blocked_no_source_passage"}
        report.append(item)
        if any(f[1] for f in floor):item["blocker"]="wet_portal_source";continue
        if rel<LIMITS["min_meaningful_lip_difference_cm"]:
            item["blocker"]="grade_difference_below_profile";continue
        if all(d):item["blocker"]="diagonal_orientation_requires_separate_exact_excavation_frame";continue
        ix=0 if d[0] else 1
        direction=(1 if d[ix]>0 else -1)
        require(d[ix] and u[ix]==v[ix]==o[ix],"nonperpendicular native site")
        def loc(s,t):
            z=list(o)
            z[ix]+=direction*s;z[1-ix]+=t
            return tuple(z)
        edge=W//2
        lip=abs(u[1-ix]-o[1-ix]);require(lip==1000,"unsupported native portal setback")
        half=LIMITS["outer_reserved_width_cm"]//2
        # The centers of two 180cm clear landing squares use 90cm at each
        # end of each run, plus the outer envelope reserved at both turns.
        midpoint=[(p[ix]-o[ix])*direction for p in (a,b)]
        # Straight cut at road center, maximum floor that preserves cover
        # under every original natural triangle in the road footprint.
        deck=[loc(s,t) for s,t in rect(-half,-edge,half,edge)]
        lo,hi,wet,_=support(tile,deck)
        floor0=math.floor(lo)-365
        total_g=[loc(s,t) for s,t in rect(-60,-lip,60,lip)]
        surf,bad_alt=support_case(tile,[total_g],lots,r)
        item["at_grade_comparison"]={"natural_120cm_window_clear":bad_alt is None,
                                    "proof":"native dry/lot-free only; no zebra, traffic, accessibility or accepted player route",
                                    "source_at_grade_extrema_cm":[str(v) for v in surf[0]] if surf else None,
                                    "blocker":bad_alt}
        drops=[h-floor0,H-floor0]
        needed=[stairs(x)+180 for x in drops]
        item["straight_screen"]={"available_run_each_side_cm":lip-edge,"min_run_including_landings_cm":needed,
                             "original_road_ground_extrema_cm":[str(lo),str(hi)],
                             "candidate_tunnel_floor_y_cm":floor0,"proof":"fails if run or dry road deck insufficient",
                             "fits":not wet and min(drops)>0 and max(needed)<=lip-edge}
        found=[]
        failure=Counter()
        for o2 in range(600,1101,25):
            for sign in (-1,1):
                k=sign*o2
                if k-half<min(midpoint) or k+half>max(midpoint):
                    failure["longitudinal_bay_not_in_actual_source_street"]+=1;continue
                crossing=[loc(s,t) for s,t in rect(k-half,-edge,k+half,edge)]
                rl,rh,rw,_=support(tile,crossing)
                if rw:failure["wet_source_road_roof"]+=1;continue
                lowfloor=math.floor(rl)-365
                ds=[h-lowfloor,H-lowfloor]
                step_counts=[math.ceil(Fraction(height,17)) for height in ds]
                required=[stairs(x)+180 for x in ds]
                if max(required)>o2:
                    failure["not_enough_length_after_turns_and_landings"]+=1;continue
                # Physical reserved corridors, not excavated polygons. Two
                # 90-degree switchback arms fit entirely alongside the real road.
                corridor=edge+235
                if corridor+half>=lip:
                    failure["no_180cm_clear_corridor_between_road_and_lot"]+=1;continue
                s,S=sorted((0,k))
                local_boxes=[
                    rect(-half,-lip,half,-corridor+half),rect(-half,corridor-half,half,lip),
                    rect(s-half,-corridor-half,S+half,-corridor+half),
                    rect(s-half,corridor-half,S+half,corridor+half),
                    rect(k-half,-corridor-half,k+half,corridor+half),
                ]
                rings=[[loc(i,j) for i,j in p] for p in local_boxes]
                g,bad=support_case(tile,rings,lots,r)
                if bad:failure[bad]+=1;continue
                floor_delta=max(h,H)-min(h,H)
                order_u=(u[1-ix]-o[1-ix])//lip
                way=[u,loc(0,order_u*corridor),loc(k,order_u*corridor),
                     loc(k,-order_u*corridor),loc(0,-order_u*corridor),v]
                footprint=bbox([p for ring in rings for p in ring])
                found.append({"reserved_floor_alignment_xz_cm":way,"requested_cutfootprints_xz_cm":rings,
                              "bottom_y_cm":lowfloor,"two_stair_run_available_cm":o2,
                              "required_run_each_including_landings_cm":required,
                              "step_counts":step_counts,"floor_lip_difference_cm":floor_delta,
                              "required_roof_top_y_cm":lowfloor+230,
                              "native_road_clear_cover_min_cm":str(rl-(lowfloor+230)),
                              "untouched_original_street_roof_xz_cm":crossing,
                              "source_dry_extrema_per_part_cm":[[str(a),str(b)] for a,b in g],
                              "required_full_C1_bounds_chunks":[footprint[0]//10000,footprint[1]//10000,
                                                                   footprint[2]//10000,footprint[3]//10000],
                              "actual_cut_or_roof_generated":False})
                break
            if found:break
        item["survey_turned_approach_refusal_counts"]=dict(failure)
        if found:item["potential_turned_space"]=found[0]
        item["blocker"]="missing_authenticated_portal_program_passage_terrain_cut_and_utilities" if found else "no_source_supported_axis_stair_approach"
    out={"schema":"STRATA_A00_DEV_FICTIONAL_PEDESTRIAN_UNDERPASS_SURVEY_V1","region":(-1,0),
         "source_context":context,"metro_sha256":plan,"nature_sha256":tile.sha,
         "source_archive_sha256":sha(raw),"assignment_sha256":ASSIGN,"design_limit_profile":LIMITS,
         "separate_prior_utility_sleeve_commit":SLEEVE_SOURCE,"utility_sleeve_used_as_passage":False,
         "survey_count":len(report),"survey":report,"admitted_tunnels":0,
         "scope":"original simulated public need and dry source topography; no structure, utilities, real mapping, cut, continuous player route or claim of separate service purposes"}
    out["content_sha256"]=digest(b"STRATA/a00-fictional-underpass-survey/v1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("assignments",type=Path)
    a=p.parse_args()
    print(canonical(survey(a.archive.read_bytes(),a.assignments.read_bytes())).decode())
