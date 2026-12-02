"""Use unchanged #47 ZIP 15641783493 and native lot receipt to test civic draft."""
import sys
from pathlib import Path

from export_dev_causal_block import build_cluster
from export_dev_civic_access import build_civic, verify_headroom
from export_dev_exteriors import canonical, check_world_solids
from verify_seam_approaches import require


def fails(f,want):
    try:
        f()
    except ValueError as exc:
        require(want in str(exc),f"unexpected rejection: {exc}")
        print(f"PASS rejected {want}")
        return
    raise AssertionError(f"expected rejection: {want}")


def test(raw, ar):
    d=build_civic(raw,ar)
    require(d["content_sha256"]=="54f525de4898f770323e98795b75b32b5896bcd1b6aaecbfc36edf24c820c393"
            and canonical(d)==canonical(build_civic(raw,ar)),"nondeterministic access geometry")
    require(d["before_footprints_preserved"] and d["no_terrain_flattening"] and
            not d["a07_walk_test_accepted"] and not d["a05_admitted"],"false acceptance claim")
    v=d["validation"]
    require(v["side_risers_cm"]==[15,14,14,14] and v["min_modeled_side_tread_cm"]==32
            and v["min_modeled_side_clearance_cm"]>=120,"outside step path invalid")
    require(len(v["frontage_steps"])==8 and sum(s["rise_cm"] for s in v["frontage_steps"])==111
            and all(s["min_run_cm"]>=73 and s["rise_cm"]<=15 for s in v["frontage_steps"]),"frontage profile drift")
    require(len(d["triangles_with_material"])==624 and len(d["raw_development_collision_solids"])==52,"mesh coverage changed")
    for i,j,k,_ in d["triangles_with_material"]:
        a,b,c=(d["positions_xzy_cm"][x] for x in (i,j,k))
        u,vv=tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c))
        require(any(u[(p+1)%3]*vv[(p+2)%3]!=u[(p+2)%3]*vv[(p+1)%3] for p in range(3)), "degenerate mesh")
    sol=d["raw_development_collision_solids"]
    check_world_solids(sol)
    fails(lambda:check_world_solids(sol+[sol[0]]),"overlapping world-space collider")
    rc=next(r for r in v["clearance_rectangles"] if r["role"]=="upper-landing-to-door")
    p,fy=rc["xz_numerator_cm"],rc["floor_cm"]
    obstacle={"kind":"extruded-quad-xzy","role":"test-blocked-doorway","corners_xz_numerator_cm":p,
              "xz_denominator":1000000,"y_range_cm":[fy+160,fy+190]}
    fails(lambda:verify_headroom([(p,fy,rc["role"])],sol+[obstacle]),"modeled free headroom/door path obstructed")
    altered=ar.replace(b"714b8b3e5cf0c71c",b"814b8b3e5cf0c71c",1)
    require(altered!=ar,"test did not alter native assignment")
    fails(lambda:build_civic(raw,altered),"assignment digest mismatch")
    old=build_cluster(raw,ar)
    require(old["content_sha256"]=="7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119",
            "previous AGC2 source pack changed")
    print("PASS exact civic frontage and terrace draft; pinned block remains unchanged")


if __name__=="__main__":
    test(Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]).read_bytes())
