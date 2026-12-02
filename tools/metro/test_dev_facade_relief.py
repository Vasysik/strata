"""Exact source aperture and route guard checks for the 08da visual relief."""
import argparse
from collections import Counter
import copy
from fractions import Fraction
import json
from pathlib import Path

from export_dev_exteriors import canonical
from export_dev_facade_relief import BASE,HOUSE,Frame,body_envelopes,build,overlap,sha


def bounds(f,vertices):
    xyz=[(*f.inverse((Fraction(x),Fraction(z))),Fraction(y)) for x,y,z in vertices]
    cols=list(zip(*xyz))
    return (*map(min,cols),*map(max,cols))


def check(base,house):
    q=build(base,house)
    assert q["content_sha256"]=="9b1ba1b49433089e6d7c5360f2fa61f32fc659f53053b91e230e1d3c1af6b990"
    assert sha(q)=="9aef4a3f757fd9907f523cf2136092d4f3c98661f44c4d25f57fa73a3f465e4d"
    assert q["base_raw_sha256"]==BASE and q["interior_raw_sha256"]==HOUSE
    assert q["render_only"] and not q["collision_records_added"] and not q["source_openings_modified"]
    f=Frame(base,house)
    vertices=q["positions_xyz_rational_cm"]
    n=len(vertices)//8
    assert len(vertices)%8==0 and n==119 and len(q["triangles_with_material"])==1428
    records=[bounds(f,vertices[k*8:(k+1)*8]) for k in range(n)]
    assert not any(overlap(a,b) for i,a in enumerate(records) for b in records[:i])
    body=body_envelopes(f,house)
    assert not any(overlap(a,b) for a in records for b in body)
    assert Counter(w["face"] for w in q["window_openings"])=={"primary":8,"rear":9,"side0":6,"side1":6}
    for w in q["window_openings"]:
        u,y,U,Y=map(Fraction,w["clear_unchanged_u_y_cm"])
        opening=f.world_box(w["face"],u,y,U,Y,-12,62)
        assert not any(overlap(opening,b) for b in records),"trim obscures an original aperture"
        k=w["first_mesh_atom"]+3
        assert len({x[1] for x in vertices[k*8:(k+1)*8]})==3,"expected real sloping sill faces"
    assert q["supported_canopy"]["depth_from_original_face_cm"]==62
    canopy=records[-3]
    assert canopy[1]==-62 and canopy[2]==f.H+242
    assert any(overlap((545,-75,f.H+180,650,2,f.H+200),b) for b in body),"test route must see bad low canopy"
    bad=copy.deepcopy(house)
    bad["doors"][0]["clear_opening_cm"][1]+=1
    try:
        build(base,bad)
    except ValueError as e:
        assert "wrong exact HEN3" in str(e)
    else:
        raise AssertionError("altered source entrance was accepted")
    assert sha(base)==BASE and sha(house)==HOUSE
    print("Exact 08da: 29 solid-window relief surrounds and above-head canopy; aperture and entrance-route clear; no changed colliders")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    p.add_argument("house",type=Path)
    a=p.parse_args()
    check(json.loads(a.base.read_bytes()),json.loads(a.house.read_bytes()))
