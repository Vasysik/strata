"""Original west/east assignment ledgers; no synthetic success."""
from fractions import Fraction
from pathlib import Path
import random
import sys

from export_dev_historical_archetypes import SourceWorld, phased_workshop
from export_dev_terrain_c1 import canonical, producer_hash

CASES=(
    ((-1,0),"69e4affc1e3686aba5d024f680795b27bf32b9a507d3d94cc279651b42d342bf","early_serial_walkup","7c3708df82a37ff29c30884739bccc2f8091c8cb46cb2276fbd495545b18ad1a"),
    ((-1,0),"6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f","late_sectional_recessed","b670397003e07f87c89ddb0316798f7ab34d8b59d8cd5736b31db2726b0f071b"),
    ((0,0),"77c2a299bb83e7e69cd0467c6273befdc75f2bba528509cdabf4b114ee9bc8a9","early_serial_walkup","7a871a8ac8291cf25644f3c76faf983c17426cb67d8c11e4046476d88025dfca"),
    ((0,0),"99c30bc147afd069baf9d02b769833f6acc78593fc184a30441ef86c9b1f74fa","late_sectional_recessed","655f865456162b8beda81e2a68aeff43ea37a0e9f2d9562a630fb6ebaf642915"),
    ((0,0),"4df94fcc419a6b7d7dba56a584fb4b0f94999b7ab0570023e3437fe4dfdf90ad","terrain_pavilion","e0ff763c0156689dbea3ba9fe5db76db4cc4285e7cd81f893a088d5753a1ae76"),
)


def expect_reject(fn,text):
    try:
        fn()
    except ValueError as e:
        assert text in str(e),str(e)
    else:
        raise AssertionError("missing rejection: "+text)


def check(raw,west,east,code_sha):
    src={(-1,0):west,(0,0):east}
    a=SourceWorld(raw,src)
    seen={}
    for key,p,form,hash in CASES:
        w=a.load(*key,p)
        assert w["archetype"]==form and w["content_sha256"]==hash and not w["playable_accepted"]
        d=w["prototype"]
        h=w["interior_handoff"]
        assert w["evidence"] and len(d["raw_development_collision_solids"])>20
        if form=="early_serial_walkup":
            assert d["levels"]==4 and Fraction(d["actual_deck_area_to_authored_lot_area"])<3
            assert not h["lift"]["local_lot_uv_per_mille"]
        elif form=="late_sectional_recessed":
            assert d["levels"]==8 and Fraction(d["actual_deck_area_to_authored_lot_area"])>5
            assert h["lift"]["local_lot_uv_per_mille"]
            assert all(len(x["stair_core_and_lift_opening_local"])==2 for x in h["floor_plates"][1:])
            assert sum(r["role"]=="lower-setback-weather-deck" for r in d["raw_development_collision_solids"])==4
        else:
            assert h["connection"]["sill_change_cm"]==68
            assert "not physically modeled" in h["connection"]["status"]
        seen[p]=canonical(w)
    cases=list(CASES)
    random.Random(63).shuffle(cases)
    b=SourceWorld(raw,src)
    assert all(canonical(b.load(*key,p))==seen[p] for key,p,_,_ in cases)
    expect_reject(lambda:SourceWorld(raw,{(0,0):west}).load(0,0,CASES[2][1]),"wrong native")
    expect_reject(lambda:b.load(0,0,CASES[0][1]),"does not belong")
    assert phased_workshop(raw,east,code_sha)["phase_geometry"]["selected"]["content_sha256"]==(
        "12a2d9f1c8316f065092c360a43287b221ccfaf16836580eaff2fce0222f7f64")
    print("Two genuine regional ledgers, three archetype families, five stable envelopes and preserved phase annex PASS")


if __name__=="__main__":
    check(*(Path(p).read_bytes() for p in sys.argv[1:4]),producer_hash(Path(__file__).parent))
