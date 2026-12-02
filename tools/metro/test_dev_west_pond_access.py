"""Source and staging gates for the West pond packet."""
import argparse
from collections import Counter
import copy
from fractions import Fraction as F
from pathlib import Path

from export_dev_west_pond_access import DOMAIN, build, canonical, sha, stage_validate


def shoreline_trace(part,axis,v):
    w=part["water"]
    q=[(F(int(x),d),F(int(z),d),y) for x,z,d,y in w["standing_water_vertices_rational_cm"]]
    result=Counter()
    for a,b,c,k in w["standing_water_triangles"]:
        tri=[q[i] for i in (a,b,c)]
        for p,r in zip(tri,tri[1:]+tri[:1]):
            if p[axis]==r[axis]==v:
                assert p!=r
                result[(k,*sorted((p,r)))]+=1
    return result


def rejects(args):
    try:
        stage_validate(*args)
    except ValueError:
        return
    raise AssertionError("altered West pond packet was staged")


def test(raw,terrain):
    r=build(raw,terrain)
    assert r["content_sha256"]=="d90444c4c2ad0eb25538596d8f3f87623e42b62a31aeeaf459cf5e24a40275bc"
    payload=canonical(r)
    assert stage_validate(raw,terrain,payload)["scope"]=="preparation_only"
    assert len(r["mixed_chunks"])==8 and len(r["dry_seam_witnesses"])==2
    assert all(len(s["exact_shared_heights_cm"])==11 for s in r["dry_seam_witnesses"])
    assert r["pool_extent_open_at_source_south_boundary"] and r["southern_source_region_missing"]==[-1,-1]
    assert r["nearest_pool_to_west_dry_boundary_cm"]=="1445000/149"
    assert r["natural_approach"]["continuous_terrain_line_of_sight_pass"]
    assert r["natural_approach"]["max_slope_permille_squared"]=="32449/5"
    assert r["natural_approach"]["plan_length_cm"]==8500
    assert r["authored_route_from_tower_street"]["total_floor_per_segment_1_100_cm"]==3642765
    assert len(r["authored_route_from_tower_street"]["directed_street_legs"])==13
    parts={tuple(ch["chunk_xz"]):ch for ch in r["mixed_chunks"]}
    for (x,z),p in parts.items():
        for axis,v,n in ((0,x*10000,(x-1,z)),(1,z*10000,(x,z-1))):
            if n in parts:
                a,b=shoreline_trace(p,axis,v),shoreline_trace(parts[n],axis,v)
                assert a==b and set(a.values())=={1}
    for fail in ("partial", "record", "obscure", "game", "shore"):
        fake=copy.deepcopy(r)
        fake.pop("content_sha256")
        if fail=="partial":
            fake["mixed_chunks"].pop()
        elif fail=="record":
            fake["dry_seam_witnesses"][0]["exact_shared_heights_cm"][0]+=1
        elif fail=="obscure":
            fake["natural_approach"]["conservative_wet_retained"]=False
        elif fail=="game":
            fake["admitted_to_game"]=True
        else:
            fake["pool_extent_open_at_source_south_boundary"]=False
        fake["content_sha256"]=sha(DOMAIN+canonical(fake))
        rejects((raw,terrain,canonical(fake)))
    rejects((raw+b" ",terrain,payload))
    rejects((raw,terrain+b" ",payload))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("dry_carrier",type=Path)
    a=p.parse_args()
    test(a.archive.read_bytes(),a.dry_carrier.read_bytes())
    print("actual West pond full known component, shoreline and dry C1 seams, source and stage denial gates PASS")
