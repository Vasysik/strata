"""Regression using original #47 sources and native (-1,0) assignment witness."""
import argparse
import hashlib
from pathlib import Path
from collections import Counter
from export_dev_exteriors import canonical
from export_dev_heavy_apartments import BASE, build, y_intersects

PINS=("1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17",
      "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63",
      "954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da")
RAW="be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2"
def sha(value): return hashlib.sha256(value).hexdigest()

def run(raw,assignments,index):
    assert tuple(map(sha,(raw,assignments,index)))==PINS
    first=build(raw,assignments,index)
    original=canonical(first)
    assert sha(original)==RAW and original==canonical(build(raw,assignments,index))
    assert first["base_raw_sha256"]==BASE
    assert first["basement"]["status"]=="blocked_existing_C1_grade_solids"
    assert first["entry_landing_anchor_xzy_numerator_cm"]==[-96250000000,46247500000,76637]
    assert len(first["apartments"])==14 and len(first["rooms"])==78 and len(first["portals"])==70
    assert len(first["fixtures"])==70 and len(first["static_overlay"]["raw_development_collision_solids"])==322
    rooms={r["room_id"]:r for r in first["rooms"]}
    for unit in first["apartments"]:
        assert {rooms[r]["use"] for r in unit["rooms"]}=={"bedroom","living","kitchen","washroom"}
        path=unit["entry_waypoints"]
        assert len(path)==3 and path[-1]!=path[0]
        for room in unit["rooms"]:
            travel=unit["room_waypoints"][room]
            assert travel[0]==path[-1] and travel[-1][2]==path[-1][2]
            assert rooms[room]["clear_width_cm"]>=143
    assert Counter(x["floor"] for x in first["apartments"])=={0:2,1:2,2:2,3:2,4:2,5:2,6:1,7:1}
    for portal in first["portals"]:
        assert portal["from"] in rooms and portal["to"] in rooms
        assert portal["default_state"]=="open" and portal["opening_angle_degrees"]==90
        variants=portal["state_payloads"]
        assert set(variants)=={"open","closed"} and canonical(variants["open"])!=canonical(variants["closed"])
        for variant in variants.values():
            assert len(variant["raw_development_collision_solids"])==1
            collider=variant["raw_development_collision_solids"][0]
            assert collider["role"]=="door-leaf" and collider["y_range_cm"]==portal["y_range_cm"]
            assert len(variant["positions_xzy_cm"])==8 and len(variant["triangles_with_material"])==12
            assert y_intersects(collider["y_range_cm"],portal["y_range_cm"])
    for args in ((raw,assignments,index+b"\n"),(raw,assignments.replace(b"b069d4fa",b"f069d4fa",1),index)):
        try: build(*args)
        except ValueError: pass
        else: raise AssertionError("tampered source was accepted")
    print("PASS exact sourced interior: 14 apartments, 56 functional rooms, 70 doors, 70 fittings. No A07/browser claim.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","index"):p.add_argument(n,type=Path)
    a=p.parse_args()
    run(*(getattr(a,n).read_bytes() for n in ("archive","assignments","index")))
