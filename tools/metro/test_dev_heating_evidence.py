"""Exact source negative for heat supply and both branch models."""
import argparse
from pathlib import Path
from survey_dev_heating_evidence import canonical,sha,build,KNOWN

def test(r,a,n):
    o=build(r,a,n)
    assert sha(canonical(o))=="c89cc6a42595579983c1d27be4047e991248e88dd39305f5f4d92c4ea4d8969e"
    assert o["native_purpose_counts"]=={"housing":377,"workshop":49,"public":32}
    assert [r["source_id"] for r in o["opposed_source_lead"]]==[KNOWN["home"],KNOWN["shop"]]
    assert [r["epoch"] for r in o["opposed_source_lead"]]==[3,2]
    assert not o["connected_heating_links"] and not o["new_geometry_or_excavation"]
    b=o["branches"]["buried"]
    assert b["existing_reserved_length_cm"]==750 and b["floor_y_cm"]==76120
    assert [z["old_people_stair_run_deficit_cm"] for z in b["elevation_and_port_screen"]]==[280,106]
    assert [z["drop_to_old_sleeve_floor_cm"] for z in b["elevation_and_port_screen"]]==[430,337]
    assert all(not z["port_defined"] for z in b["elevation_and_port_screen"])
    assert o["branches"]["above_grade"]["native_dry_comparison_only"]
    assert o["branches"]["above_grade"]["carriageway_would_be_crossed"]
    for rr in ((r,a+b"\n",n),(r,a,n+b"\n")):
        try:build(*rr)
        except ValueError as e:assert "wrong native" in str(e)
        else:raise AssertionError("foreign native heat input accepted")
    print("Exact opposed source lead and both negative heat branches pass; no heat/allocation generated")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","ensemble"):p.add_argument(n,type=Path)
    a=p.parse_args()
    test(*(getattr(a,n).read_bytes() for n in ("archive","assignments","ensemble")))
