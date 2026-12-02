"""Exact morphology-preserving road regression on actual #47 input only."""
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from export_dev_heavy_ensemble import open_ensemble
from export_dev_rational_street import (
    MATERIAL, Source, build, check_collision_polygons, ground, line_strip, tessellate,
)
from export_dev_exteriors import canonical
from verify_seam_approaches import require


def fail(fn, want):
    try:
        fn()
    except ValueError as exc:
        require(want in str(exc), f"unexpected rejection {exc}")
        print(f"PASS rejected {want}")
        return
    raise AssertionError(f"expected rejection {want}")


def test(raw,tsv,index):
    d=build(raw,tsv,index)
    require(d["content_sha256"]=="edc3e3009c515ecaadde19e0e9a6b660434d4582bfa2e5d7d12dd2013b22c0e8"
            and canonical(d)==canonical(build(raw,tsv,index)), "nondeterministic source street")
    require(d["natural_terrain_unchanged"] and not d["controller_accepted"] and not d["has_new_collision"],
            "projection unexpectedly changed gameplay")
    require(sorted(j["source_width_cm"] for j in d["source_frontage_junctions"])==[500,800],
            "source street widths missing")
    counts=d["counts"]
    require(counts["unique_surface_vertices"]==105 and counts["total_triangles"]==177 and
            counts["internal_shared_edges"]==250 and counts["boundary_edges"]==31,
            "expected constrained triangle arrangement")
    require(counts["flush_walkway_components"]==3 and counts["all_walkway_components_join_asphalt"],
            "supported walks are not edge-joined")
    require(sum(r["status"]=="proved-flush-bend-join" for r in d["sidewalk_segments"])==4,
            "bend treatment disconnected")
    s=Source(raw,(-1,0),(0,0))
    for x,y,z in (tuple(map(Fraction,p)) for p in d["positions_xyz_rational_cm"]):
        ym,wet=s.tiles[(x//400000,z//400000)].ground(x,z)
        require(ym==y//1 and not wet,"surface differs from authentic A03 terrain")
    vertices=d["positions_xyz_rational_cm"]
    counts=Counter()
    for a,b,c,_ in d["triangles_with_material"]:
        require(len({a,b,c})==3 and all(0<=i<len(vertices) for i in (a,b,c)),"bad triangle indices")
        for x,y in ((a,b),(b,c),(c,a)):
            counts[tuple(sorted((x,y)))]+=1
    require(set(counts.values())=={1,2} and sum(c==1 for c in counts.values())==31,"unreconciled mesh edge")
    start,*_,end=d["centerline_xz_cm"]
    x,z=end[0]-start[0],end[1]-start[1]
    fail(lambda:ground(s,line_strip(start,end,-250,250),[(x,z)]),"surface overlaps a source lot")
    actual_wet=next(t for t in s.triangles((-12,7)) if t[-1])
    a,b,c=actual_wet[0]
    x,z=(Fraction(a[i]+b[i]+c[i],3) for i in (0,1))
    wet_quad=[(x-20,z-20),(x+20,z-20),(x+20,z+20),(x-20,z+20)]
    fail(lambda:ground(s,wet_quad,[]),"surface includes unresolved or high-risk water")
    a,b=d["centerline_xz_cm"][:2]
    patches=ground(s,line_strip(a,b,-250,250),[(b[0]-a[0],b[1]-a[1])])
    nominal=[(MATERIAL["connector"],*p) for p in patches]
    require(len(nominal)>=2,"source slope seam is not exercised")
    tessellate(nominal)
    m,p,r,y,gx,gz=nominal[1]
    broken=[nominal[0],(m,p,r,y+1,gx,gz),*nominal[2:]]
    fail(lambda:tessellate(broken),"reconciled neighbors disagree about height")
    _,_,_,get=open_ensemble(raw,tsv,index)
    target,_=get("6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f")
    solids=target["raw_development_collision_solids"]
    overlap=[(Fraction(x,1000000), Fraction(z,1000000)) for x,z in solids[0]["corners_xz_numerator_cm"]]
    fail(lambda:check_collision_polygons([overlap],solids),"street surface overlaps an actual architecture/approach prism")
    print("PASS actual rational street and all source-constraint negatives")


if __name__=="__main__":
    i=Path(sys.argv[3]) if len(sys.argv)>3 else Path(__file__).with_name("agc2-cluster-index.json")
    test(Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]).read_bytes(),i.read_bytes())
