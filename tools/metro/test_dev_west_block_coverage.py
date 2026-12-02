"""Audit exact inventories and distinct safe generated facade variants."""
import argparse
from pathlib import Path
from fractions import Fraction

from export_dev_facade_relief import Frame,body_envelopes,overlap
from export_dev_west_block_coverage import HISTORIC,build,load_facade,sha

GOLD="1e8ac43d953737bb572f016aca65521f5561335c663a07864a24079fee3d66f6"
EXPECTED={
 "08da":("9aef4a3f757fd9907f523cf2136092d4f3c98661f44c4d25f57fa73a3f465e4d",29,3),
 "736c":("aa5046dde803c158ffa8afb0e1a6bbc30da2bdd9445383485cd911fad4112dec",49,5),
 "b481":("48e0a480cc4b96ca359b9c846314a6ba225dc711764ba1ff9c93bfd440eab8d6",49,5),
}

def check(*args):
    report=build(*args)
    assert sha(report)==GOLD
    rows={r["parcel_id"]:r for r in report["parcels"]}
    cold=set(report["cold_shell_parcels"])
    modeled=set(report["modeled_interior_parcels"])
    assert len(rows)==37 and len(cold)==32 and len(modeled)==5 and (modeled|cold)==set(rows) and not cold&modeled
    assert all(rows[p]["interactable"]=="not_verified" for p in cold)
    assert sum(x["controller_entry_proved_in_separate_variant"] for x in rows.values())==3
    assert sum(x["browser_interaction_proved_in_separate_variant"] for x in rows.values())==2
    assert all("not_evaluated" in x["inclusion_in_current_browser_binary"] for x in rows.values())
    palettes=set()
    for p in HISTORIC:
        layout,facade=load_facade(*args[:3],args[-1],p)
        hash,n,f=EXPECTED[p[:4]]
        assert sha(facade)==hash and len(facade["window_openings"])==n and layout["floors"]==f
        assert facade["collision_records_added"]==0 and not facade["source_openings_modified"]
        assert rows[p]["regenerated_facade_sha256"]==hash and rows[p]["layout_raw_sha256"]==sha(layout)
        palettes.add(tuple(sorted(facade["materials"])))
    assert len(palettes)==3
    try:
        load_facade(*args[:3],args[-1],sorted(cold)[0])
    except ValueError as e:
        assert "no independently modeled" in str(e)
    else:
        raise AssertionError("an unsupported shell acquired fabricated trim/clearance")
    print("37 exact roster records / 5 modeled interiors / 32 cold shells / 3 aperture-supported differentiated facades")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","cohort","ensemble_index","historic_source"):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    check(*(getattr(a,n).read_bytes() for n in ("archive","assignments","cohort","ensemble_index")),a.historic_source)
