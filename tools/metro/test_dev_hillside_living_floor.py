"""Real unmodified basement + compatible living floor geometry."""
import copy
import hashlib
from pathlib import Path
import sys

from export_dev_exteriors import canonical
from export_dev_hillside_living_floor import (
    BASEMENT_RAW, DECK, PARCEL, area_covered, build, compose,
    geometric_route, no_cut_conflict, overlaps, rect,
)
from export_dev_hillside_podval import build as basement_build


def expect_reject(fn,needle):
    try:
        fn()
    except ValueError as e:
        assert needle in str(e),str(e)
    else:
        raise AssertionError("missing guard "+needle)


def check(raw,assign,carrier):
    original=basement_build(raw,assign,carrier)
    make=build(raw,assign,carrier)
    assert hashlib.sha256(canonical(original)).hexdigest()==BASEMENT_RAW
    assert make["content_sha256"]=="a7bfdb63df32fec93adc5353d5ea75482e472a62f84b93b0562e7d98988d454f"
    assert make["parcel_id"]==PARCEL and make["source_epoch"]==2
    assert make["above_grade_storeys"]==1 and make["exact_deck_y_cm"]==DECK
    assert len(make["source_rooms"])==6 and len(make["geometric_household_routes_xzy_cm"])==7
    assert make["preserved_lower_route_points"]==24 and make["inherited_cut_unchanged"]
    assert len(make["raw_development_collision_solids"])==61 and len(make["triangles_with_material"])==732
    assert not make["a05_canonical_accepted"] and not make["physics_accepted"]
    assert len(make["bearing_geometry_witness"])==15
    trans=[x["basement_bearing_roles"] for x in make["bearing_geometry_witness"]
           if x["upper_role"]=="transverse-bearing-post"]
    assert trans==[["storage-bearing-left"],["storage-bearing-right"]]
    upper=[rect(r) for r in make["raw_development_collision_solids"]]
    lower=[rect(r) for r in original["raw_development_collision_solids"]]
    assert not any(overlaps(p,q) for p in upper for q in lower)
    assert not any(overlaps(p,(730,290,870,845,DECK,DECK+211)) for p in upper)
    assert canonical(original)==canonical(basement_build(raw,assign,carrier))
    broken=copy.deepcopy(original)
    broken["terrain_cut_requirement"]["cut_mask_xz_cm"][0]=(-88649,51950)
    expect_reject(lambda:compose(broken),"unexpected exact cut")
    expect_reject(lambda:no_cut_conflict(upper,broken),"misaligned basement mask")
    expect_reject(lambda:no_cut_conflict(upper+[(735,310,865,345,DECK,DECK+20,"plug")],original),
                  "obstructs exact open basement stairwell")
    bad=next(r for r in lower if r[-1]=="storage-bearing-left")
    assert area_covered((585,845,620,875),[bad])
    assert not area_covered((735,845,820,875),[bad])
    walls=upper+[(770,205,830,220,DECK,DECK+220,"bad foyer wall")]
    expect_reject(lambda:geometric_route(walls,[(800,150,DECK),(800,225,DECK)]),"route blocked")
    print("Two source-bound dwellings / 15 bearing groups / 7 upper witnesses / 24 original cellar points; no A07 runtime admission.")


if __name__=="__main__":
    check(*(Path(p).read_bytes() for p in sys.argv[1:4]))
