"""Run against original SHA-256-pinned A03 #47 archive."""
import argparse
from collections import Counter
import copy
from fractions import Fraction as F
from pathlib import Path

from export_dev_mixed_stream_patch import DOMAIN, build, canonical, sha, validate


def reject(raw,payload):
    try:
        validate(raw,payload)
    except ValueError:
        return
    raise AssertionError("invalid or unverified packet was accepted")


def test(raw):
    o=build(raw)
    assert o["content_sha256"]=="a834b664da6d733f5313bc46ed7099959aa1cc6bf8ef7c75b3c8720a2d2b2756"
    assert validate(raw,canonical(o))["exact_source_import_pass"]
    assert not validate(raw,canonical(o))["admitted_to_game"]
    for p in o["patches"]:
        assert not p["old_dry_C1_record_exists"]
        assert len(p["terrain_triangles"])==29 and len(p["flowing_water_triangles"])==9
        cx,cz=p["chunk_xz"]
        v=[tuple(map(F,a)) for a in p["positions_rational_xyz_cm"]]
        edges=Counter()
        for t in p["terrain_triangles"]:
            q=[v[i] for i in t]
            for a,b in zip(q,q[1:]+q[:1]):
                edges[a,b]+=1
        for (a,b),c in edges.items():
            assert c==1
            if (b,a) not in edges:
                assert a[0]==b[0] and a[0] in (cx*10000,(cx+1)*10000) or (
                    a[2]==b[2] and a[2] in (cz*10000,(cz+1)*10000))
    bank=o["bank_control"]
    assert bank["length_cm"]==18000 and bank["nominal_width_cm"]==200
    assert bank["left_margin_from_cut_cm"]==500 and bank["conservative_source_wet_mask_retained"]
    assert bank["control_xyz_cm"][0]==["19000","239473/5","281000"]
    assert bank["control_xyz_cm"][-1]==["19000","236401/5","299000"]
    assert bank["max_exact_slope_permille_squared"]=="14282/5"
    assert not bank["existing_A10_route_connected"] and not o["admitted_to_game"]
    for variant in ("partial","reordered","geometry","mask","promoted","falsely_closed"):
        n=copy.deepcopy(o)
        n.pop("content_sha256")
        if variant=="partial":
            n["patches"].pop()
        elif variant=="reordered":
            n["patches"].reverse()
        elif variant=="geometry":
            p=n["patches"][0]
            p["positions_rational_xyz_cm"][0][1]="0"
            p.pop("content_sha256")
            p["content_sha256"]=sha(DOMAIN+b"chunk\0"+canonical(p))
        elif variant=="mask":
            n["patches"][0]["source_corner_height_water_flood_kind_flags_NW_NE_SW_SE"][0][2]=0
        elif variant=="promoted":
            n["admitted_to_game"]=True
        else:
            n["open_port_contract"]={}
        n["content_sha256"]=sha(DOMAIN+canonical(n))
        reject(raw,canonical(n))
    reject(raw,canonical(o)[:-1]+b',"admitted_to_game":false}')
    reject(raw+b"\n",canonical(o))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    test(p.parse_args().archive.read_bytes())
    print("mixed reach full surface, four seams, bank controls, staged import and tamper gates PASS")
