"""Regression with real #47 archive, exact tower lifecycle JSON and western heavy ensemble."""
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from export_dev_service_sleeve import build, canonical, check_clearance


def reject(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("invalid input was accepted")


def main(raw,history,ensemble):
    result=build(raw,history,ensemble)
    assert result==build(raw,history,ensemble)
    assert result["content_sha256"]=="fd4adb7730547f7ccdb6b7bf83a3c8f380b84582404d3b5fa6532133bf354ffc"
    assert result["minimum_designed_cover_cm"]=="135157/1000"
    assert result["checked_ensemble_solid_count"]==5881 and len(result["raw_solids_xyz_cm"])==6
    assert result["sealed_void_clear_dimensions_xyz_cm"]==[140,210,710]
    assert all(not result[k] for k in ("connected_to_premises","heat_supply_confirmed","player_access",
                                        "collision_admitted","natural_ground_changed"))
    points=result["positions_xyz_cm"]
    edges=Counter()
    adjacency=defaultdict(set)
    for i,j,k,tag in result["triangles_with_surface"]:
        assert len({i,j,k})==3 and tag
        a,b,c=map(points.__getitem__,(i,j,k))
        assert sum(len({a[v],b[v],c[v]})==1 for v in range(3))==1
        for p,q in ((i,j),(j,k),(k,i)):
            edges[tuple(sorted((p,q)))]+=1
            adjacency[p].add(q)
            adjacency[q].add(p)
    assert set(edges.values())=={2}, "open or nonmanifold service lining"
    missing=set(adjacency)
    groups=0
    while missing:
        queue=[min(missing)]
        groups+=1
        while queue:
            v=queue.pop()
            if v in missing:
                missing.remove(v)
                queue.extend(adjacency[v])
    assert groups==2, "outer and closed inner shell must be separate"
    footprint=result["outer_footprint_xz_cm"]
    lo,hi=result["unapplied_excavation_envelope_xyz_cm"]
    d=1000000
    intrusion={"draft":{"raw_development_collision_solids":[{
        "xz_denominator":d,"corners_xz_numerator_cm":[[x*d,z*d] for x,z in footprint],
        "y_range_cm":[lo[1]+1,hi[1]-1]}]}}
    reject(lambda: check_clearance(footprint,lo[1],hi[1],{"test":intrusion}))
    change=deepcopy(history)
    change["engineering_reviews"][0]["status"]="built"
    reject(lambda: build(raw,change,ensemble))
    change=deepcopy(ensemble)
    change["forms"].pop(result["survey_only_parcels"][0])
    reject(lambda: build(raw,history,change))
    print("PASS 7.5m sealed 120-face sleeve, 5,881 exact solids checked; no portal or claimed heat supply")

if __name__=="__main__":
    archive,h,e=map(Path,sys.argv[1:])
    main(archive.read_bytes(),json.loads(h.read_bytes()),json.loads(e.read_bytes()))
