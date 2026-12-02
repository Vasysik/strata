"""Actual West utility-route rejection tests with exact generated inputs."""
import argparse
import copy
import json
from pathlib import Path

from survey_dev_west_utility import build


def verify(inputs):
    result=build(*inputs)
    assert result==build(*inputs)
    assert result["content_sha256"]=="c6ccc77482d5ef5cf3e61def466d161a6d2293aef5dfa14cc50e05c2a2f59cd6"
    assert not result["connection_admitted"] and not result["new_terrain_or_mesh_emitted"]
    public,workshop=result["hillside_candidates"]
    assert [r["frontage_distance2_cm2"] for r in (public,workshop)]==[46353698,68270698]
    assert public["nearest_ensemble_parcel"].startswith("4222fff")
    assert workshop["nearest_ensemble_parcel"].startswith("2fdde0a") and workshop["nearest_planned_parcel"].startswith("9e251a2")
    for candidate in (public,workshop):
        assert not candidate["conservative_source_wet"] and not candidate["trial_cover_ok"]
        assert candidate["cellar_blocking_solid_roles"]==["right-retaining-wall"]
    assert public["destination_and_third_party_solid_hits"] and not workshop["destination_and_third_party_solid_hits"]
    assert len(workshop["crossed_street_ids"])==1
    assert [j["stair_run_deficit_with_game_landings_cm"] for j in result["opposed"]["descent_screens"]]==[280,106]
    assert not result["opposed"]["physical_heat_plant_verified"]
    for ix,r in enumerate(inputs):
        alt=list(inputs)
        if isinstance(r,bytes):
            alt[ix]=r+b"\n"
        else:
            alt[ix]=copy.deepcopy(r)
            alt[ix]["tamper"]=True
        try:
            build(*alt)
        except ValueError:
            pass
        else:
            raise AssertionError(f"altered input {ix} accepted")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","ensemble","podval","hillside_cut","tower_history"):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    verify([a.archive.read_bytes(),json.loads(a.ensemble.read_bytes()),a.podval.read_bytes(),
            a.hillside_cut.read_bytes(),json.loads(a.tower_history.read_bytes())])
    print("actual West candidates rejected; all five source tamper cases rejected")
