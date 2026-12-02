"""Independent height, watertight seam and swept-path checks on actual AGW1."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

from export_dev_agw1_north_paving import (
    ASPHALT, JOIN, LIMIT, Source, build, canonical, no_overlap, sha, swept, uncovered,
)


def native_height(point,source):
    x,z=point
    heights=set()
    k,l=x//10000,z//10000
    for u in (k-1,k):
        for v in (l-1,l):
            for corners,y,gx,gz,wet in source.triangles((u,v)):
                signs=[(b[0]-a[0])*(z-a[1])-(b[1]-a[1])*(x-a[0])
                       for a,b in zip(corners,corners[1:]+corners[:1])]
                if min(signs)>=0:
                    assert not wet
                    ax,az=corners[0]
                    heights.add(y+Fraction(gx*(x-ax)+gz*(z-az),10000))
    assert len(heights)==1
    return next(iter(heights))


def verify_height(model,source):
    for a,b,c in model["positions_xyz_rational_cm"]:
        x,y,z=map(Fraction,(a,b,c))
        assert Fraction(-110000)<=x<=Fraction(-70000) and 40000<=z<=60000
        assert y==native_height((x,z),source),"height off exact native A03 plane"


def check(raw,assign,cohort,carrier,manifest):
    p=build(raw,assign,cohort,carrier,manifest)
    assert sha(canonical(p))=="f63791c830fad8a515213106ca675b0c1452844c6fc291a21da87f8e28ab6ddf"
    assert p["content_sha256"]=="7d5d09cfc650bec51a0e377ac0bd1f0c06246ff47a0e538105d27112d7e172f7"
    assert p["render_only"] and not p["physical_colliders_added"] and not p["terrain_records_changed"]
    source=Source(raw,(-1,0),(0,0))
    verify_height(p,source)
    pts=[(Fraction(x),Fraction(z)) for x,_,z in p["positions_xyz_rational_cm"]]
    assert len(pts)==len(set(pts))==72
    edges=defaultdict(list)
    faces=[]
    for a,b,c,tag in p["triangles_with_material"]:
        u,v,w=(pts[i] for i in (a,b,c))
        assert (v[0]-u[0])*(w[1]-u[1])<(v[1]-u[1])*(w[0]-u[0]),"incorrect upward face"
        faces.append((tag,[w,v,u]))
        for i,j in ((a,b),(b,c),(c,a)):
            edges[tuple(sorted((i,j)))].append((i,j))
    assert Counter(map(len,edges.values()))=={1:37,2:139}
    assert all(len(r)==1 or r[0]==r[1][::-1] for r in edges.values())
    assert Counter(t[3] for t in p["triangles_with_material"])=={ASPHALT:99,JOIN:6}
    assert len(p["original_source_streets"])==12 and p["coverage_cropped_segment_ordinals"]==[4,5,6,7]
    for a,b in zip(p["active_route_world_xz_cm"],p["active_route_world_xz_cm"][1:]):
        assert uncovered(swept(a,b,60),faces)==0
    assert uncovered(swept((-100000,60000),(-97500,60000),60),faces)>0
    # Tarnished/doubled physical propositions are separate explicit negatives.
    t=dict(p)
    t["positions_xyz_rational_cm"]=[["-100000","0","59900"]]
    try:
        verify_height(t,source)
    except AssertionError as e:
        assert "native A03 plane" in str(e)
    else:
        raise AssertionError("height edit was accepted")
    try:
        build(raw,assign,cohort,carrier,manifest.rstrip(b"\n")+b" ")
    except ValueError as e:
        assert "untrusted source" in str(e)
    else:
        raise AssertionError("changed spatial preflight was accepted")
    try:
        no_overlap(faces,[faces[0][1]],"doubled exact paving")
    except ValueError as e:
        assert "doubled exact paving" in str(e)
    else:
        raise AssertionError("doubled exact mesh footprint was accepted")
    print("AGW1 rendering-only north pavement: 105 original-A03 triangles, 139 paired edges, every 1.2m route leg covered")


if __name__=="__main__":
    check(*(Path(v).read_bytes() for v in sys.argv[1:6]))
