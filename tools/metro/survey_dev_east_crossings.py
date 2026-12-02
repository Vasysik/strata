"""Source-bound East standing-water crossing feasibility survey, not a bridge.
Search budget and provisional design envelope are explicit in the receipt.
"""
import argparse
from fractions import Fraction as F
import io
from itertools import combinations
import math
from pathlib import Path
import zipfile

from export_dev_water_layer import ARCHIVE_SHA256, canonical, region_water, sha
from export_natural_support import area2, bbox, clip, cross, support
from verify_seam_profile import Tile, coords

SEARCH_XZ = (74000, 92000, 30000, 50000)
MAX_CHORD_CM = 12500
MIN_CHORD_CM = 2500
MIN_BEARING_LENGTH_CM = 300
MIN_CORRIDOR_WIDTH_CM = 350
SAMPLE_STEP_CM = 500
PROVISIONAL_MAX_UNSUPPORTED_CM = 4500


def footprint(p, q, half, lo=F(0), hi=F(1)):
    dx, dz = q[0]-p[0], q[1]-p[1]
    n = max(abs(dx), abs(dz))
    ux, uz = F(-dz*half,n), F(dx*half,n)
    # L-infinity offset: never undersize physical corridor, conservative diagonals.
    return [(p[0]+k*dx+s*ux,p[1]+k*dz+s*uz)
            for k,s in ((lo,-1),(hi,-1),(hi,1),(lo,1))]


def overlap(p,q):
    x0,x1,z0,z1=bbox(p)
    a,b,c,d=bbox(q)
    if max(x0,a)>=min(x1,b) or max(z0,c)>=min(z1,d):
        return False
    if sum(u[0]*v[1]-u[1]*v[0] for u,v in zip(q,q[1:]+q[:1]))<0:
        q=q[::-1]
    for s,t in zip(q,q[1:]+q[:1]):
        p=clip(p,s,t)
        if not p:
            return False
    return bool(area2(p))


def bearing(tile,p,q,half,at_end):
    # floor distance yields a conservative physical >=300cm bearing rectangle.
    d=math.isqrt(sum((a-b)**2 for a,b in zip(p,q)))
    t=F(MIN_BEARING_LENGTH_CM,d)
    poly=footprint(p,q,half,1-t,1) if at_end else footprint(p,q,half,0,t)
    lo,hi,wet,_=support(tile,poly)
    return dict(natural_ground_extrema_cm=[str(lo),str(hi)], conservative_wet=wet)


def build(raw):
    faces,_,lineage=region_water(raw,0,0)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows=[s.split("\t") for s in archive.read("0_0/metro.tsv").decode().splitlines()]
        tile=Tile(archive.read("0_0/nature.bin"),rows[0])
    waters=[(list(p),y,k) for p,y,k in faces]
    roads=sorted((r[2],int(r[4]),*[coords(v) for v in r[5].split(";")])
                 for r in rows if r[0]=="S")
    lots=[[coords(v) for v in r[7].split(";")] for r in rows if r[0]=="L"]
    road_polys=[(name,footprint(a,b,width//2)) for name,width,a,b in roads]
    direct=[]
    for (name,width,p,q),(_,poly) in zip(roads,road_polys):
        if not any(overlap(poly,w) for w,_,_ in waters):
            continue
        direct.append(dict(street_id=name,endpoints_xz_cm=[p,q],
                           bearings=[bearing(tile,p,q,width//2,end) for end in (False,True)]))
    x0,x1,z0,z1=SEARCH_XZ
    nodes=sorted({n for _,_,p,q in roads for n in (p,q)
                  if x0<=n[0]<=x1 and z0<=n[1]<=z1})
    half=MIN_CORRIDOR_WIDTH_CM//2
    shortlist=[]
    counts=dict(length_ok=0, standing_water_intersection=0, lot_clear=0, both_bearings_dry=0)
    for p,q in combinations(nodes,2):
        length2=sum((a-b)**2 for a,b in zip(p,q))
        if not MIN_CHORD_CM**2<=length2<=MAX_CHORD_CM**2:
            continue
        counts["length_ok"]+=1
        poly=footprint(p,q,half)
        water=[y for w,y,_ in waters if overlap(poly,w)]
        if not water:
            continue
        counts["standing_water_intersection"]+=1
        if any(overlap(poly,lot) for lot in lots):
            continue
        counts["lot_clear"]+=1
        land=[bearing(tile,p,q,half,end) for end in (False,True)]
        if any(b["conservative_wet"] for b in land):
            continue
        counts["both_bearings_dry"]+=1
        d=math.isqrt(length2)
        n=max(1,(d+SAMPLE_STEP_CM-1)//SAMPLE_STEP_CM)
        run=longest=0
        wet_stations=[]
        for i in range(n):
            wet=support(tile,footprint(p,q,half,F(i,n),F(i+1,n)))[2]
            if wet:
                run+=1
                wet_stations.append(i)
            else:
                run=0
            longest=max(longest,run)
        conflicts=[name for name,road in road_polys
                   if overlap(footprint(p,q,half,F(1,n),F(n-1,n)),road)]
        shortlist.append(dict(endpoints_xz_cm=[p,q],length_squared_cm2=length2,bearings=land,
                              standing_water_high_cm=max(water),wet_station_count=n,
                              conservative_wet_station_indices=wet_stations,
                              wet_bearing_exclusion_run_cm_at_full_corridor_width=str(F(longest*d,n)),
                              exceeds_provisional_full_corridor_screen=longest*d>n*PROVISIONAL_MAX_UNSUPPORTED_CM,
                              nonterminal_road_overlaps=conflicts))
    result=dict(schema="STRATA_DEV_EAST_CROSSING_SURVEY_V1",archive_sha256=ARCHIVE_SHA256,**lineage,
                authored_streets=len(roads),tested_lots=len(lots),direct_water_crossings=direct,
                study_bounds_xmin_xmax_zmin_zmax_cm=SEARCH_XZ,network_nodes_in_bounds=len(nodes),
                chord_policy=dict(min_cm=MIN_CHORD_CM,max_cm=MAX_CHORD_CM,nominal_min_width_cm=MIN_CORRIDOR_WIDTH_CM,
                                  bearing_cm=MIN_BEARING_LENGTH_CM,max_station_cm=SAMPLE_STEP_CM,
                                  provisional_full_corridor_wet_run_limit_cm=PROVISIONAL_MAX_UNSUPPORTED_CM),
                chord_counts=counts,shortlist=shortlist,
                bridge_geometry_generated=False,street_network_changed=False,physics_admitted=False,
                limitations=["bounded first-pass survey, not proof no bridge can exist",
                             "full-width wet support screen is conservative; local pier foundations not surveyed",
                             "no admitted approach, foundation, or separation/clearance over existing routes"])
    return {**result,"content_sha256":sha(b"STRATA/A03/east-crossing-survey-v1\0"+canonical(result))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--verified-east",action="store_true",help="verify the pinned actual East survey outcome")
    args=p.parse_args()
    raw=args.archive.read_bytes()
    receipt=build(raw)
    if args.verified_east:
        assert receipt["authored_streets"]==529 and receipt["tested_lots"]==344
        assert [x["street_id"][:10] for x in receipt["direct_water_crossings"]]==["94a5eaf46b","bd84984313"]
        assert all(any(b["conservative_wet"] for b in x["bearings"]) for x in receipt["direct_water_crossings"])
        assert len(receipt["shortlist"])==1
        [c]=receipt["shortlist"]
        assert c["endpoints_xz_cm"]==[(77500,35000),(87500,42500)] and c["standing_water_high_cm"]==73185
        assert c["exceeds_provisional_full_corridor_screen"] and len(c["nonterminal_road_overlaps"])==3
        assert c["wet_bearing_exclusion_run_cm_at_full_corridor_width"]=="6500"
        assert receipt["content_sha256"]=="a572a86be57e3c14fa196a4a829f692bcbb3b3c31aa4dc7f7b42eea41dd0338c"
        assert receipt==build(raw)
        try:
            build(raw[:-1]+bytes([raw[-1]^1]))
        except ValueError as exc:
            assert str(exc)=="unexpected A03/A04 source archive"
        else:
            raise AssertionError("altered archive admitted")
    print(canonical(receipt).decode())
