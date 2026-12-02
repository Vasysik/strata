"""Opt-in planned parent land reservation, separate from frozen organic lots.

No mutable planner pass, mergers, assigned capacities, generated interior, or
canonical map edits. The v1 profile studies two adjacent sections only.
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path

from export_dev_adjacent_source import World
from export_dev_exteriors import BytesTable, canonical, digest
from export_dev_local_alignment import positive, swept
from export_natural_support import support
from audit_lot_assignments import verify
from verify_seam_approaches import parse, require
from verify_seam_profile import coords

SCHEMA="STRATA_A00_DEV_PLANNED_HOUSING_PARENT_RESERVE_V1"
PINS={
    (-1,0):"941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63",
    (0,0):"4a1ef459d24114a1ae978749cd6420fe80889df8ea2c9b84ecda934f02f399a2",
}
PROFILE={"id":"two-bank-early-logical-section-dev1","minimum_frontage_cm":3500,
         "minimum_buildable_depth_cm":1350,"minimum_porch_reserve_cm":100,
         "road_min_width_cm":800,"epoch_min":3,"minimum_observed_own_capacity":108,
         "max_dry_exact_relief_cm":260}


class Refusal(ValueError):
    pass


def reason(test,name):
    if not test:
        raise Refusal(name)


def sha(p):
    return hashlib.sha256(p).hexdigest()


def bbox(poly):
    xs,zs=zip(*poly)
    return min(xs),min(zs),max(xs),max(zs)


def fast_intersects(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])


def surface_ring(a,b,c,d):
    return [(a,b),(c,b),(c,d),(a,d)]


def interval_cover(target,edges):
    front,back=target
    witness=[]
    for a,b,key in sorted(edges):
        if b<=front or a>front:
            continue
        witness.append(key)
        front=max(front,b)
        if front>=back:
            return witness
    raise Refusal("discontinuous_source_frontage")


def axis_basis(lot,street):
    corners=list(map(coords,lot[7].split(";")))
    p,q,r,s=corners
    ax,az=q[0]-p[0],q[1]-p[1]
    bx,bz=s[0]-p[0],s[1]-p[1]
    reason(bool(ax)!=bool(az) and bool(bx)!=bool(bz) and ax*bx+az*bz==0
           and r==(p[0]+ax+bx,p[1]+az+bz),"unsupported_exact_lot_alignment")
    cols=(0,1) if ax else (1,0)
    U=1 if (ax or az)>0 else -1
    V=1 if (bx or bz)>0 else -1
    def uv(point):
        return ((point[cols[0]]-p[cols[0]])*U,(point[cols[1]]-p[cols[1]])*V)
    def xz(u,v):
        coord=[None,None]
        coord[cols[0]]=p[cols[0]]+U*u
        coord[cols[1]]=p[cols[1]]+V*v
        return tuple(coord)
    a,b=map(uv,map(coords,street[5].split(";")))
    reason(a[1]==b[1]<0,"source_street_not_parallel_to_frontage")
    return uv,xz,abs(ax or az),abs(bx or bz),a[1]


def protected_polygon(row):
    return list(map(coords,row[7].split(";")))


def sources(raw,assignments,region):
    require(region in PINS and sha(assignments)==PINS[region],"unrecognized exact assignment receipt")
    world=World(raw)
    tile,context,plan,streets,buckets,_,_=world.region(*region)
    table=world.archive.read(f"{region[0]}_{region[1]}/metro.tsv")
    verify(BytesTable(table),BytesTable(assignments))
    rows=parse(table)[4]
    events={r[2]:r for line in assignments.decode().splitlines()[1:] if (r:=line.split("\t"))}
    return tile,context,plan,streets,rows,events


def allocate(raw,assignments,region):
    tile,context,plan,streets,rows,events=sources(raw,assignments,region)
    out={"schema":SCHEMA,"scope":"opt-in development only; no applied land transfer, demolition, capacity or utility edits",
         "source_region_xz":region,"source_planning_context":context,"metro_sha256":plan,
         "assignments_sha256":sha(assignments),"nature_tile_sha256":tile.sha,
         "input_archive_sha256":sha(raw),"profile":PROFILE,"original_lots_changed":0,
         "roads_or_utility_records_changed":0,"floor_geometry_generated":False,
         "utility_clearance":"NO_DATA: reservation only; utilities must be surveyed before construction",
         "accepted_source_reservations":[],"typed_refusals":[]}
    lots=[(r[2],protected_polygon(r)) for r in rows["L"]]
    blockers=[("authored_lot",key,bbox(p),p) for key,p in lots]
    for key,r in streets.items():
        a,b=map(coords,r[5].split(";"))
        q=swept(a,b,int(r[4])//2)
        blockers.append(("authored_road",key,bbox(q),q))
    # Keep authored planning approaches as provisional protected strips too.
    # They are not paved/assigned roads. This adds a refusal, never a new right.
    for r in rows["P"]:
        p=list(map(coords,r[5].split(";")))
        for a,b in zip(p,p[1:]):
            q=swept(a,b,250)
            blockers.append(("planned_approach",r[1],bbox(q),q))
    widths=(3500,3700,3900,4100,4200)
    for lot in sorted(rows["L"],key=lambda r:r[2]):
        key=lot[2]
        e=events[key]
        if e[7]!="housing":
            continue
        if int(e[6])<PROFILE["epoch_min"] or int(e[11])<PROFILE["minimum_observed_own_capacity"]:
            out["typed_refusals"].append({"parcel_id":key,"reason":"housing_profile_unmet_epoch_or_assignment"})
            continue
        ds=int(e[9])-int(e[10])
        try:
            reason(ds>=int(e[11]),"housing_demand_not_enough_for_larger_parent")
            owner=streets[e[3]]
            reason(int(owner[4])>=PROFILE["road_min_width_cm"],"source_road_too_narrow_for_two_section_parent")
            uv,xz,old_width,old_depth,line=axis_basis(lot,owner)
            fronts=[]
            for road in streets.values():
                if road[1]!=lot[1] or int(road[3])>int(e[6]) or int(road[4])<800:
                    continue
                a,b=map(uv,map(coords,road[5].split(";")))
                if a[1]==b[1]==line:
                    fronts.append((*sorted((a[0],b[0])),road[2]))
            reason(fronts,"missing_native_collinear_frontage")
        except Refusal as exc:
            out["typed_refusals"].append({"parcel_id":key,"reason":str(exc)})
            continue
        attempts=Counter()
        good=[]
        # Smallest usable reserve first; extend only into unclaimed land around host.
        for width in widths:
            if width<old_width:continue
            base_depth=max(old_depth,PROFILE["minimum_buildable_depth_cm"]+PROFILE["minimum_porch_reserve_cm"])
            for left in sorted(set(range(old_width-width,1,100))|{0,(old_width-width)//2}):
                right=left+width
                polygon=[xz(*p) for p in surface_ring(left,0,right,base_depth)]
                bnd=bbox(polygon)
                if any((u//400000,v//400000)!=region for u,v in polygon):
                    attempts["reserve_crosses_original_region"]+=1
                    continue
                try:
                    reason(not any(positive(polygon,r["parent_pending_boundary_xz_cm"])
                                   for r in out["accepted_source_reservations"]),
                           "reserve_conflicts_with_other_opt_in_candidate")
                    line_ids=interval_cover((left,right),fronts)
                    reason(owner[2] in line_ids,"missing_authored_host_street_in_chain")
                    # Need no loss of any occupied lot or road, including
                    # the complete future plan already in the source.
                    blocked=next(((label,name) for label,name,bb,p in blockers
                                  if name!=key and fast_intersects(bnd,bb) and positive(polygon,p)),None)
                    reason(not blocked,"reserve_intersects_"+blocked[0] if blocked else "")
                    lo,hi,wet,area=support(tile,polygon)
                    reason(not wet and area==2*width*base_depth,"wet_or_incomplete_parent_support")
                    reason(hi-lo<=PROFILE["max_dry_exact_relief_cm"],"natural_relief_requires_engineered_site")
                    access=[]
                    for u in (left+width//4,right-width//4):
                        # 1.20m witness to authored road center, not an
                        # engineered/paved access assertion. Clear of third-party lots.
                        a,b=xz(u,line),xz(u,0)
                        a_poly=swept(a,b,60)
                        a_bb=bbox(a_poly)
                        reason(not any(label=="authored_lot" and name!=key and fast_intersects(a_bb,bb) and positive(a_poly,p)
                                       for label,name,bb,p in blockers),"real_two_entries_cross_other_lot")
                        wl,wh,ww,aa=support(tile,a_poly)
                        reason(not ww and aa>0 and wh-wl<=150,"entry_native_support_requires_engineering")
                        key_from=min(z for p,q,z in fronts if p<=u<=q)
                        access.append({"road_attachment_xz_cm":a,"plot_ingress_xz_cm":b,"road_id":key_from,
                                       "dry_native_y_cm":[str(wl),str(wh)]})
                    require(len(access)==2 and access[0]["road_attachment_xz_cm"]!=access[1]["road_attachment_xz_cm"],
                            "collapsed access pair")
                except Refusal as exc:
                    attempts[str(exc)]+=1
                    continue
                porch=PROFILE["minimum_porch_reserve_cm"]
                middle=left+width//2
                slices=[]
                for l,r in ((left,middle),(middle,right)):
                    section=[xz(*p) for p in surface_ring(l,porch,r,base_depth)]
                    floor_min,floor_max,floor_wet,floor_area=support(tile,section)
                    require(not floor_wet and floor_area==2*(r-l)*(base_depth-porch),
                            "dry parent support not inherited by a section")
                    slices.append({"pending_buildable_polygon_xz_cm":section,
                                   "reserved_width_depth_cm":[r-l,base_depth-porch],
                                   "natural_exact_support_range_cm":[str(floor_min),str(floor_max)]})
                good.append((width*base_depth,abs(2*left+width-old_width),left,{
                    "host_parcel_id":key,"host_assignment_id":e[1],"epoch":int(e[6]),
                    "retained_host_original_ordered_corners_xz_cm":protected_polygon(lot),
                    "parent_pending_boundary_xz_cm":polygon,"original_host_capacity_raw":int(e[11]),
                    "observed_unmet_raw_before_assignment":ds,"reserve_width_depth_cm":[width,base_depth],
                    "actual_contiguous_road_ids":line_ids,"two_native_frontage_ingress_witnesses":access,
                    "exact_dry_support_range_cm":[str(lo),str(hi)],"usable_depth_after_front_porch_cm":base_depth-100,
                    "reserved_strip_frame_cm":{"left":left,"right":right,"depth":base_depth},
                    "unallocated_extension_area_cm2":width*base_depth-old_width*old_depth,
                    "future_A05_required":"dry foundation choice and two independent section cores; utilities untouched/unresolved",
                    "two_buildable_section_envelopes":slices,
                    "site_phase_model":"alternative initial design for same original assignment; not an applied replacement",
                    "capacity_reallocated":0,"merge_applied":False,"active_player_admitted":False,
                }))
            if good:break
        if good:
            winner=min(good,key=lambda t:t[:3])[3]
            winner["parent_reserve_id"]=digest(b"STRATA/a00-housing-parent-reserve/dev1",winner)
            out["accepted_source_reservations"].append(winner)
        else:
            out["typed_refusals"].append({"parcel_id":key,"reason":"no_contiguous_supported_unallocated_parent",
                                           "attempt_refusal_counts":dict(attempts)})
    out["content_sha256"]=digest(b"STRATA/a00-planned-housing-study/dev1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("rx",type=int)
    p.add_argument("rz",type=int)
    p.add_argument("--reserve-parent",action="store_true",required=True)
    arg=p.parse_args()
    print(canonical(allocate(arg.archive.read_bytes(),arg.assignments.read_bytes(),(arg.rx,arg.rz))).decode())
