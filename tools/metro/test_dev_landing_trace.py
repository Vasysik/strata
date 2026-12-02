"""Verify the placed cue on the exact tower, optionally with its apartment overlay."""
import argparse
from pathlib import Path

from bind_dev_landing_trace import bind
from export_dev_site_lifecycle import build_sources, require

p = argparse.ArgumentParser(description=__doc__)
for n in ("archive","assignments","index","building"):
    p.add_argument(n,type=Path)
p.add_argument("--apartment-overlay",type=Path)
a = p.parse_args()
w = build_sources(a.archive.read_bytes(),a.assignments.read_bytes(),a.index.read_bytes())
raw = a.building.read_bytes()
basic = bind(w,raw)
require(basic["content_sha256"]=="4249111e4e79056a1dd70eaf8837730063e42a13c736b171da6c5c30d6588dae",
        "drift in placement output")
require(basic["location"]["solid_index"] == 0 and not basic["ui_or_runtime_admitted"],
        "unexpected game admission or floor")
for bad in (raw+b"\n", b"{}"):
    try:
        bind(w,bad)
    except ValueError as e:
        require(str(e)=="unverified tower bytes", "wrong tamper rejection")
    else:
        raise AssertionError("tampered tower accepted")
if a.apartment_overlay:
    overlay = a.apartment_overlay.read_bytes()
    rich = bind(w,raw,overlay)
    require(rich["apartment_geometry"]["room_id"]=="floor-0-common-landing"
            and rich["apartment_geometry"]["clear_in_all_door_states_at_anchor"],
            "room binding/clearance missing")
    require(rich["location"]==basic["location"] and rich["trace"]==basic["trace"], "cue moved")
    try:
        bind(w,raw,overlay+b"\n")
    except ValueError as e:
        require(str(e)=="unverified apartment overlay bytes", "wrong overlay rejection")
    else:
        raise AssertionError("tampered apartment accepted")
    print("verified tower+apartment trace", rich["content_sha256"])
print("verified original tower trace", basic["content_sha256"])
