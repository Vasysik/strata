"""Run real eligibility against the exact AGW2 route and reject foreign provenance."""
import argparse
from collections import Counter
from pathlib import Path
from export_dev_exteriors import canonical
from export_dev_west_housing_eligibility import build,sha

KEYS=("archive","assignments","cohort","roster","coverage","carrier","route")

def check(args):
    p=build(*args)
    assert sha(canonical(p))=="3ec21eec5811ee09426bd71e03440da5ea9a7e6f9c641f1a9ab263209ade8fe8"
    assert p["cold_residential_count"]==29
    assert Counter(row["eligibility"] for row in p["all_cold_residential"])=={
        "rectangular_layout_study_candidate":19,
        "angled_parcel_needs_separate_frame_solution":7,
        "needs_separate_support_or_entry_proof":3}
    a,b=p["selected_for_independent_layout_study"]
    assert [a["parcel_id"][:8],b["parcel_id"][:8]]==["43bd92c4","69e4affc"]
    assert [a["exact_floor_count"],b["exact_floor_count"]]==[3,5]
    assert all(r["source_tiles_required"]==[[-10,5]] and r["natural_entry_120cm_dry"] for r in (a,b))
    assert all(r["declared_resident_occupancy"] is None and not r["door_and_access_admission"] for r in (a,b))
    damaged=list(args);damaged[-1]=damaged[-1].rstrip()+b" "
    try:build(*damaged)
    except ValueError as e:assert "foreign source eligibility" in str(e)
    else:raise AssertionError("altered route accepted")
    print("29 actual cold homes / 19 geometric studies / 2 dissimilar route-adjacent priorities; no layout admission")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in KEYS:p.add_argument(n,type=Path)
    a=p.parse_args()
    check([getattr(a,n).read_bytes() for n in KEYS])
