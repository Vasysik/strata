"""Reproduce the exact location manifest and reject insufficient source bounds."""
import base64
import json
from pathlib import Path
import sys

from audit_dev_one_world import (
    HILL, START, Source, canonical, physical_corridor, run, sha,
)


def check(west,historic,zipfile):
    result=run(west,historic,zipfile)
    assert result["content_sha256"]=="d5bce24290137e7a5a899d528c4c5a62867b26d3790a8eaa17292f7df8e9b95d"
    assert sha(canonical(result))=="5b99a51bc004fe5fd94f3b5efa53c172b3810c92349c9ba4c7254c83e627bb67"
    assert not result["runtime_or_traversal_accepted"]
    assert result["placement"]["untouched_verified_parcels"]==36
    assert not result["placement"]["geometry_overlap_across_packages"]
    p=result["HEN3_to_HCL1_witness"]
    assert len(p)==12 and tuple(p[0]["a_xz_cm"])==START and tuple(p[-1]["b_xz_cm"])==HILL
    assert result["HEN3_to_HCL1_total_witness_length_cm"]==28336
    q=result["shorter_natural_alternate_segments"]
    assert result["shorter_natural_alternate_planar_length_cm"]==18534
    assert [i for i in q if i["authored_street_id"] is None]==[q[-2]]
    raw=(west/"source/source47.zip").read_bytes()
    records=json.loads((west/"player/successor-input/dev-terrain.json").read_bytes())["chunks"]
    tiles={tuple(item["chunk"]):item for item in records}
    natural=Source(raw,(-1,0),(0,0))
    cut=[(-89700,50550),(-88650,50550),(-88650,51950),(-89700,51950)]
    # Exact raw authored north centerline is not sufficient: player-width
    # bounds go out of the inherited z=60000 wall. Correct inward offset.
    try:
        physical_corridor((-100000,60000),(-97500,60000),natural,tiles,[],cut)
    except ValueError as e:
        assert "inherited C1 window" in str(e)
    else:
        raise AssertionError("incorrectly passed 1.2m corridor on exposed top boundary")
    print("Exact 08da shell-reuse + HCL cut separation + signed C1 route preflight PASS; runtime not tested")


if __name__=="__main__":
    check(*(Path(v) for v in sys.argv[1:4]))
