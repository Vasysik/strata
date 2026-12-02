"""Run exact before/after attachment on the real east receipts, not mocks."""
from pathlib import Path
import sys

from export_dev_civic_access import verify_headroom
from export_dev_east_block import EastBlock
from export_dev_east_workshop_phases import build, evidence, model, source_pressures
from export_dev_heavy_ensemble import Builder
from export_dev_terrain_c1 import canonical, producer_hash

HOST="08e1e087f1291b219f19a4ab8bb5a46c565dd1c0014b2685f3ce39ffa4447179"


def expect_reject(fn,text):
    try:
        fn()
    except ValueError as e:
        assert text in str(e),str(e)
    else:
        raise AssertionError("no rejection: "+text)


def run(raw,tsv,code):
    block=EastBlock(raw,tsv,code)
    package=build(block)
    variant=package["selected"]
    before,after=variant["stages"]
    site=block.sites[variant["parcel_id"]]
    assert variant["parcel_id"]==HOST and package["supported_hosts"]==1
    assert variant["reported_evidence"]["unmet_at_start"]==189
    assert variant["reported_evidence"]["later_observed_epoch"]==3
    assert variant["reported_evidence"]["host_source_epoch"]==2
    assert variant["content_sha256"]=="12a2d9f1c8316f065092c360a43287b221ccfaf16836580eaff2fce0222f7f64"
    assert before["additional_floor_area_cm2"]=="0" and after["additional_floor_area_cm2"]=="2881494/5"
    assert before["source_sill_cm"]==after["source_sill_cm"]==74805
    assert before["frontage_stair_treads"]==after["frontage_stair_treads"]==[{"run_cm":737,"rise_cm":10}]
    assert after["internal_clear_width_cm"]==216 and not after["passage_a07_admitted"]
    old,now=(v["geometry"]["raw_development_collision_solids"] for v in (before,after))
    # Independent center passage slice through old wall and new door: no pass
    # in old stage, enough headroom through precise opening in the later stage.
    g=Builder(site,block.tile)
    corridor=[(g.poly((440,580,560,700)),74805,"old-wall-vs-new-portal")]
    expect_reject(lambda:verify_headroom(corridor,old),"obstructed")
    verify_headroom(corridor,now)
    old_floors=[r for r in old if r["role"]=="stage-one-bearing-floor-slab"]
    new_floors=[r for r in now if r["role"].endswith("-bearing-floor-slab")]
    assert len(old_floors)==1 and len(new_floors)==2 and old_floors[0]==new_floors[0]
    assert len(set(new_floors[0]["corners_xz_numerator_cm"]) &
               set(new_floors[1]["corners_xz_numerator_cm"]))==0  # narrow annex, wider host
    a=new_floors[0]["corners_xz_numerator_cm"]
    b=new_floors[1]["corners_xz_numerator_cm"]
    assert a[2][0]==a[3][0]==b[0][0]==b[1][0]
    mats={r[-1] for r in after["geometry"]["triangles_with_material"]}
    assert {"later-cast-concrete-with-seams","original-weathered-panel",
            "later-corrugated-annex-roof","original-monitor-aged-glass"}<=mats
    # Preserve frozen east exact prior; impossible source demands don't silently
    # fabricate a later work order, and wet unsupported lots cannot overbuild.
    assert block.cohort()["content_sha256"]=="fdf1e92c522a3c44886e93d5e8e69b17ebc3f94d0688479155e1c4fbc8388b3e"
    streets,frames,network,groups=source_pressures(block)
    expect_reject(lambda:evidence(block.events[HOST],streets,frames,network,{}),"no connected later")
    blocked=next(p for p,v in package["rejected_workshop_hosts"].items() if "footprint" in v)
    expect_reject(lambda:model(block,blocked,(streets,frames,network,groups)),"footprint")
    assert canonical(build(EastBlock(raw,tsv,code)))==canonical(package)
    print("Real two phases PASS: supported 57.63m2 annex, unchanged host threshold, old wall blocks/revised portal clears; player not admitted")


if __name__=="__main__":
    run(Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]).read_bytes(),producer_hash(Path(__file__).parent))
