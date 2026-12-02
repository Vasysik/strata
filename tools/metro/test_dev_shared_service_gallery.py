"""Adopt an actual historically ordered western pair, reject fake portals."""
from fractions import Fraction
import hashlib
from pathlib import Path
import sys

from export_dev_historical_archetypes import SourceWorld
from export_dev_shared_service_gallery import (
    Ground, REGION, as_solid, build, canonical, check_portal, generate, site,
)

SOUTH="6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f"
NORTH="aa01a3b6dda54b17316cd594f5050ad23548429a9f1ff7461fca3a0bcb0a951e"


def reject(fn,text):
    try:
        fn()
    except ValueError as e:
        assert text in str(e)
    else:
        raise AssertionError("missing guard: "+text)


def run(raw,tsv,index):
    p=build(raw,tsv,index)["selected"]
    assert p["content_sha256"]=="c131b98b4d5e57e3b96e69713dbdb9f8ecab31fe304a2214f34fe8034b9891cf"
    assert hashlib.sha256(canonical(p)).hexdigest()=="0f92807321e1ed0fc968f9e80db0f52e4cf72a8ccfadfa90b0eda5736c72377e"
    assert set(p["participants"])=={SOUTH,NORTH}
    assert p["assignment_epoch_chronology"]==[3,2] and p["separate_modeled_link_epoch"]==3
    assert p["door_span_cm"]=="458" and p["rise_cm"]==58 and p["tread_depth_cm"]==30
    assert p["clear_width_between_screens_cm"]==212 and Fraction(p["clear_underpass_cm"])==Fraction(32616,125)
    assert p["alternative_frontage_planar_length_cm"]==5810
    assert p["original_installed_runtime_unchanged"] and p["no_physical_game_pass"]
    assert len(p["verified_parcel_bearing_paths"])==4
    overlay=p["geometry"]["raw_development_collision_solids"]
    assert len(overlay)==34
    assert len([s for s in overlay if s["role"]=="continuous-gallery-stringer"])==2
    src=SourceWorld(raw,{REGION:tsv})
    for user,face,walk in ((SOUTH,47320,76925),(NORTH,47778,76983)):
        old=src.load(*REGION,user)
        new=p["participants"][user]["modeled_revision"]
        start=new["witness_xzy_cm"][1]
        assert new["source_prototype_content_sha256"]==old["content_sha256"]
        assert new["superseded_solid_ordinals"] and not new["private_apartment_program_present"]
        gap=sorted((face,start))
        reject(lambda:check_portal(old["prototype"]["raw_development_collision_solids"],gap,-96250,walk),"obstructed")
        check_portal(new["raw_development_collision_solids"],gap,-96250,walk)
    road=Ground(raw,overlay)
    assert not road.deny(*p["ground_underpass_xz_cm"])
    assert all(not road.deny(a,b) for a,b in zip(p["alternative_frontage_route_xz_cm"],
                                                p["alternative_frontage_route_xz_cm"][1:]))
    low=as_solid((-96370,47550,-96130,47650,76750,76800),"bad-overhead")
    assert Ground(raw,overlay+[low]).deny(*p["ground_underpass_xz_cm"])=="gallery prevents ground clearance"
    reject(lambda:generate(src,(site(src,SOUTH),site(src,SOUTH))),"no ordered source phase")
    reject(lambda:build(raw,tsv,index+b"\n"),"unverified cohort")
    print("Real western gallery PASS: preserved old shells, two new common interfaces, dry underpass, independent street fallback; no controller claim")


if __name__=="__main__":
    run(*(Path(p).read_bytes() for p in sys.argv[1:4]))
