"""Actual successor ensemble geometry and baseline preservation regression."""
import hashlib
import sys
from pathlib import Path

from export_dev_causal_block import build_cluster
from export_dev_civic_access import build_civic, verify_headroom
from export_dev_exteriors import canonical, check_world_solids
from export_dev_heavy_ensemble import build_ensemble, open_ensemble
from verify_seam_approaches import require


def fails(f,want):
    try:
        f()
    except ValueError as exc:
        require(want in str(exc),f"unexpected rejection {exc}")
        print(f"PASS rejected {want}")
        return
    raise AssertionError(f"expected rejection: {want}")


def test(raw, ar, index):
    e=build_ensemble(raw,ar,index)
    require(e["content_sha256"]=="76734aac37c87b6f3a56d96c907fbb581a3850a9e26055889c32750d5e2638c6",
            "expected stable actual morphology")
    require(e["stats"]["old_site_count"]==37 and e["stats"]["new_site_count"]==37 and not e["rejected"],
            "selected real source streets changed")
    require(e["stats"]["old_elongated_footprints_ge_1500_permille"]==0 and
            e["stats"]["new_elongated_footprints_ge_1500_permille"]==35 and
            max(e["stats"]["old_vertical_extent_cm"])==1535 and
            max(e["stats"]["new_vertical_extent_cm"])==2360, "source variety not reproduced")
    tall=next(v["draft"] for v in e["forms"].values() if v["kind"]=="late-stepped-heavy-panel-slab")
    civic=next(v["draft"] for v in e["forms"].values() if v["kind"]=="terraced-public-with-outdoor-access")
    d=tall["decision"]
    require(d["levels"]==8 and len(set(d["plates_local_coordinates"]))==3 and
            len(d["internal_stairs_rise_run_cm"])==7 and d["assigned_capacity_raw"]==108 and
            d["modeled_unserved_capacity_raw"]==50 and d["no_fill_cut"],"unsupported or synthetic stepped mass")
    require(all(sum(s[0] for s in f)==280 and all(r<=15 and t>=39 for r,t in f)
                for f in d["internal_stairs_rise_run_cm"]),"vertical access geometry changed")
    for v in e["forms"].values():
        g=v["draft"]
        for i,j,k,_ in g["triangles_with_material"]:
            a,b,c=(g["positions_xzy_cm"][x] for x in (i,j,k))
            u,w=tuple(y-x for x,y in zip(a,b)),tuple(y-x for x,y in zip(a,c))
            require(any(u[(p+1)%3]*w[(p+2)%3]!=u[(p+2)%3]*w[(p+1)%3] for p in range(3)), "degenerate mesh")
    sol=tall["raw_development_collision_solids"]
    check_world_solids(sol)
    fails(lambda:check_world_solids(sol+[sol[0]]),"overlapping world-space collider")
    rc=next(r for r in d["clearance_rectangles"] if r["role"]=="internal-tread")
    p,fy=rc["xz_numerator_cm"],rc["floor_cm"]
    obstacle={"kind":"extruded-quad-xzy","role":"test-blocked-tread","corners_xz_numerator_cm":p,
              "xz_denominator":1000000,"y_range_cm":[fy+180,fy+190]}
    fails(lambda:verify_headroom([(p,fy,rc["role"])],sol+[obstacle]),"modeled free headroom/door path obstructed")
    require(canonical(civic)==canonical(build_civic(raw,ar)),"proved civic mesh changed")
    _,_,_,load=open_ensemble(raw,ar,index)
    require(load(tall["parcel_id"])[0]==tall,"lazy tall parcel differs from whole ensemble")
    fails(lambda:open_ensemble(raw,ar,index+b" "),"wrong verified cohort source index")
    require(build_cluster(raw,ar)["content_sha256"]=="7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119",
            "verified 37 baseline changed")
    require(not e["a05_admitted"] and not e["physics_accepted"], "unverified game promotion")
    print("PASS 37 actual source parcels, independent stair/overlap/geometry checks, original proofs unchanged")


if __name__=="__main__":
    p=Path(__file__).parent
    i=Path(sys.argv[3]) if len(sys.argv)>3 else p/"agc2-cluster-index.json"
    test(Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]).read_bytes(),i.read_bytes())
