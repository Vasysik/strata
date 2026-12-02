"""Exact source survey regression; attempts never masquerade as admitted routes."""
import argparse
from pathlib import Path
from fractions import Fraction
from survey_dev_pedestrian_underpass import canonical,sha,survey

def check(raw,tsv):
    o=survey(raw,tsv)
    assert sha(canonical(o))=="c7294995178b98ae18de7911ba391832b827b9c7849e88cd1c8978b59c90963b"
    assert o["survey_count"]==6 and o["admitted_tunnels"]==0 and not o["utility_sleeve_used_as_passage"]
    p={s["original_street_id"][:8]:s for s in o["survey"]}
    turned=[s for s in p.values() if s.get("potential_turned_space")]
    assert len(turned)==4
    for s in turned:
        assert not s["straight_screen"]["fits"] and s["at_grade_comparison"]["natural_120cm_window_clear"]
        assert s["blocker"]=="missing_authenticated_portal_program_passage_terrain_cut_and_utilities"
        g=s["potential_turned_space"]
        assert len(g["reserved_floor_alignment_xz_cm"])==6 and max(g["required_run_each_including_landings_cm"])<=g["two_stair_run_available_cm"]
        assert Fraction(g["native_road_clear_cover_min_cm"])>=135 and not g["actual_cut_or_roof_generated"]
        assert not s["proven_walkable"]
    assert p["2dc75662"]["native_end_height_difference_cm"]==186 and "diagonal" in p["2dc75662"]["blocker"]
    assert p["f6ceb3e5"]["blocker"]=="grade_difference_below_profile"
    assert p["8b7844b5"]["potential_turned_space"]["required_full_C1_bounds_chunks"]==[-7,7,-7,7]
    try:survey(raw,tsv+b"\n")
    except ValueError as e:assert "wrong original" in str(e)
    else:raise AssertionError("altered assignment accepted")
    print("Six genuine endpoint pairs / four dry turned reserves / zero accepted passages; old sleeve unchanged")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("assignments",type=Path)
    a=p.parse_args()
    check(a.archive.read_bytes(),a.assignments.read_bytes())
