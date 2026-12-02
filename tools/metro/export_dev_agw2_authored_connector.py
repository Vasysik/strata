"""Exact source-only four-band AGW2 authored walking fixture, no new roads."""
import argparse
from collections import defaultdict
import heapq
import json
import math
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO

from audit_dev_one_world import (
    ARCHIVE,ASSIGN,CARRIER,PLAN,WORLD,Source,c1_height,cached,physical_corridor,point_on,sha,
)
from export_dev_exteriors import canonical,digest
from export_dev_heavy_ensemble import open_ensemble
from export_dev_west_block_coverage import HISTORIC,INDEX,load_facade
from verify_seam_approaches import require
from verify_seam_profile import coords

PRE="5b99a51bc004fe5fd94f3b5efa53c172b3810c92349c9ba4c7254c83e627bb67"
BANDS=((-110000,-100000),(-102000,-97000),(-98000,-90000),(-91000,-70000))
NAMES=("08da","b481","736c","HCL1")
P=(( -100000,51250),(-102500,51250),(-97500,56250),(-87500,51250))


def graph(rows):
    by_id={r[2]:(*map(coords,r[5].split(";")),int(r[4])) for r in rows if r[:2]==["S","1"]}
    adj=defaultdict(list)
    for k,(a,b,_) in by_id.items():
        pts=sorted({a,b,*(p for p in P if point_on(a,b,p))})
        for u,v in zip(pts,pts[1:]):
            if all(-110000<=x<=-70000 and 40000<=z<=60000 for x,z in (u,v)):
                n=math.isqrt(sum((x-y)**2 for x,y in zip(u,v)))
                adj[u].append((n,v,k));adj[v].append((n,u,k))
    return by_id,adj


def shortest(adj,a,b):
    heap=[(0,a,())]
    seen=set()
    while heap:
        m,p,route=heapq.heappop(heap)
        if p in seen:continue
        seen.add(p)
        if p==b:return [(a,None),*route]
        for n,q,k in adj[p]:
            if q not in seen:heapq.heappush(heap,(m+n,q,(*route,(q,k))))
    raise ValueError("no named authored short route")


def build(raw,ar,cohort,ensemble,carrier,pre,historic):
    require([sha(b) for b in (raw,ar,ensemble,carrier,pre.rstrip(b"\n"))]
            ==[ARCHIVE,ASSIGN,INDEX,CARRIER,PRE],"foreign route inputs")
    with ZipFile(BytesIO(raw)) as z:
        rows=[l.split("\t") for l in z.read("-1_0/metro.tsv").decode().splitlines()]
    roads,adj=graph(rows)
    require(not any(q==(-100000,57500) for _,q,_ in adj[(-97500,57500)]),
            "old unauthored break no longer true")
    root=json.loads(pre)
    pose_source=json.loads(carrier)
    require(pose_source["experimental_source_world_id"]==WORLD and root["source_planning_context"]==PLAN,
            "source ground identities mismatch")
    tiles={tuple(t["chunk"]):t for t in pose_source["chunks"]}
    obstacles=[]
    _,_,_,load=open_ensemble(raw,ar,cohort)
    for item in json.loads(ensemble)["parcels"]:
        id=item["parcel_id"]
        shape,_=load(id)
        require(sha(canonical(shape))==item["raw_sha256"],"foreign original 37 parcel")
        shape=shape.get("civic",shape)
        if id in HISTORIC:
            layout,_=load_facade(raw,ar,cohort,historic,id)
            # Original same shell remains. Including the removed decks is
            # conservative here; no street witness is inside the building.
            obstacles.extend(layout["raw_development_collision_solids"])
            for d in layout["doors"]:
                for s in ("open","closed"):
                    obstacles.extend(d["state_payloads"][s]["raw_development_collision_solids"])
        obstacles.extend(shape["raw_development_collision_solids"])
    obstacles=cached(obstacles)
    source=Source(raw,(-1,0),(0,0))
    cut=[(-89700,50550),(-88650,50550),(-88650,51950),(-89700,51950)]
    groups=[]
    for i,(a,b) in enumerate(zip(P,P[1:])):
        path=shortest(adj,a,b)
        pts=[(x,min(z,59900)) for (x,z),_ in path]
        if i==0:pts[0]=(-100000,51249)
        fragments=[]
        for a,b,(_,k) in zip(pts,pts[1:],path[1:]):
            fragments.append({"a_xz_cm":a,"b_xz_cm":b,"original_street_id":k,"author_width_cm":roads[k][2],
                              **physical_corridor(a,b,source,tiles,obstacles,cut,roads[k])})
        groups.append({"from":NAMES[i],"to":NAMES[i+1],"fragments":fragments,
                       "path_planar_length_floor_cm":sum(math.isqrt(sum((x-y)**2 for x,y in zip(a,b))) for a,b in zip(pts,pts[1:])),
                       "exact_c1_ground_waypoints_xzy_cm":[[x,z,str(c1_height((x,z),tiles))] for x,z in pts]})
    poses=[]
    for stage,ab,point in ((0,(1,0),(-101000,52500)),(1,(0,1),(-101000,52500)),
                           (1,(1,2),(-97500,52500)),(2,(2,1),(-97500,50000)),
                           (2,(1,2),(-97500,59900)),(2,(2,3),(-90500,59900))):
        x,z=point
        inset=min(min(x-BANDS[i][0],BANDS[i][1]-x,z-40000,60000-z) for i in ab)
        require(inset>=60,"pose lacks both geometry window inner margins")
        fragment=next((f for f in groups[stage]["fragments"] if point_on(f["a_xz_cm"],f["b_xz_cm"],point)),None)
        require(fragment is not None,"pose not on verified street witness")
        poses.append({"stage":stage,"band_from_to":ab,"pose_xzy_cm":[*point,str(c1_height(point,tiles))],
                      "inward_margin_including_z_cm":inset,"source_street_id":fragment["original_street_id"]})
    out={"schema":"STRATA_A00_DEV_AGW2_AUTHORED_CONNECTOR_V1","source_plan":PLAN,"source_world":WORLD,
         "unchanged_spatial_preflight_sha256":PRE,"inherited_carrier_sha256":CARRIER,
         "band_x_bounds_cm":BANDS,"band_common_z_bounds_cm":[40000,60000],"min_proved_width_cm":120,
         "authored_fragments_in_visit_order":groups,"candidate_handoff_poses":poses,
         "excluded_no_source_road_gap_xz_cm":[(-97500,57500),(-100000,57500)],
         "no_road_or_collision_edits":True,"controller_or_actual_near_completeness_proved":False,
         "scope":"original source dry footprint and unloaded geometric window margins; exact A07 packet closure/budget and same-pose motion still separate"}
    out["content_sha256"]=digest(b"STRATA/a00-agw2-authored-connector/v1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","cohort","ensemble","carrier","preflight","historic_source"):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    print(canonical(build(*(getattr(a,n).read_bytes() for n in ("archive","assignments","cohort","ensemble","carrier","preflight")),
                          a.historic_source)).decode())
