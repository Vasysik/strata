"""Source-only geometry/occupation regression on both actual native receipts."""
import argparse
from collections import Counter
import hashlib
from pathlib import Path

from export_dev_planned_housing_reserve import (
    Refusal,allocate,canonical,coords,interval_cover,positive,sources,swept,support,
)

EAST="99c30bc147afd069baf9d02b769833f6acc78593fc184a30441ef86c9b1f74fa"
WEST="ccb110a4ee01cc6a2348388661d447132bf454ce41e101109161901482633271"

def reject(f,text):
    try:
        f()
    except ValueError as e:
        assert text in str(e)
    else:
        raise AssertionError("unexpected success: "+text)


def check(raw,w,e):
    before=[hashlib.sha256(s).hexdigest() for s in (raw,w,e)]
    counts=[]
    for region,tsv,expected,n in (
        ((-1,0),w,"1d5c84597863c7a0896ddbd6198ac128a326019b82e802efbac91e6a8a069a1f",1),
        ((0,0),e,"a919b6d4bc6b26f816436315176d3727fa12595e3dabc6d1007e7cff80d92e91",2),
    ):
        result=allocate(raw,tsv,region)
        assert result["content_sha256"]==expected
        assert not result["original_lots_changed"] and not result["roads_or_utility_records_changed"]
        entries=result["accepted_source_reservations"]
        assert len(entries)==n
        tile,_,_,street,source,events=sources(raw,tsv,region)
        states=Counter(x["reason"] for x in result["typed_refusals"])
        attempts=Counter()
        for row in result["typed_refusals"]: attempts.update(row.get("attempt_refusal_counts",{}))
        assert states["housing_profile_unmet_epoch_or_assignment"]>0
        assert states["housing_demand_not_enough_for_larger_parent"]>0
        assert attempts["reserve_intersects_authored_lot"]>0
        assert attempts["wet_or_incomplete_parent_support"]>0
        for parent in entries:
            p=parent["host_parcel_id"]
            poly=parent["parent_pending_boundary_xz_cm"]
            origin=next(r for r in source["L"] if r[2]==p)
            assert parent["retained_host_original_ordered_corners_xz_cm"]==list(map(coords,origin[7].split(";")))
            assert parent["observed_unmet_raw_before_assignment"]==int(events[p][9])-int(events[p][10])
            assert parent["epoch"]>=3 and parent["original_host_capacity_raw"]==108
            assert not parent["merge_applied"] and not parent["capacity_reallocated"]
            assert parent["reserve_width_depth_cm"]==[3500,1500]
            assert not support(tile,poly)[2]
            assert not any(positive(poly,list(map(coords,r[7].split(";")))) for r in source["L"] if r[2]!=p)
            assert not any(positive(poly,swept(*list(map(coords,r[5].split(";"))),int(r[4])//2))
                           for r in street.values())
            assert [r["reserved_width_depth_cm"] for r in parent["two_buildable_section_envelopes"]]==[[1750,1400]]*2
            assert len(parent["two_native_frontage_ingress_witnesses"])==2
        counts.append([r["host_parcel_id"] for r in entries])
    assert counts[0]==[WEST] and counts[1][0]==EAST
    assert before==[hashlib.sha256(s).hexdigest() for s in (raw,w,e)]
    reject(lambda:allocate(raw,w,(0,0)),"unrecognized exact assignment receipt")
    reject(lambda:interval_cover((0,100),[(0,50,"a"),(51,100,"b")]),"discontinuous_source_frontage")
    print("Three actual source-supported alternatives; era, pressure, wet, lot, road and source-identity guards exercised")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","west_assignments","east_assignments"):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    check(*(getattr(a,k).read_bytes() for k in ("archive","west_assignments","east_assignments")))
