"""Run against original SHA-256-pinned A03 #47 archive."""
import argparse
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from export_dev_flowing_reach import build, projected, cross
from export_dev_water_layer import canonical


def edge_segments(chunk, field, axis, seam):
    vertices=[tuple(map(F,v)) for v in chunk["positions_rational_xyz_cm"]]
    result=Counter()
    for i,j,k in chunk[field]:
        face=[vertices[t] for t in (i,j,k)]
        assert cross(*projected(face))<0
        for a,b in zip(face,face[1:]+face[:1]):
            if a[axis]==b[axis]==seam:
                result[tuple(sorted((a,b)))]+=1
    return result


def verify(raw):
    r=build(raw)
    assert r["content_sha256"]=="c2408fa64885ef7ea51ed9e8f61eb3d95d5692701e06f729acadc826a3aad66b"
    assert canonical(r)==canonical(build(raw))
    assert r["checked_lots"]==344 and r["checked_road_strips"]==529
    assert not r["old_terrain_bytes_changed"] and not r["physics_admitted"]
    assert F(r["absolute_cut_max_cm"])<236
    chunks={tuple(p["chunk_xz"]):p for p in r["chunks"]}
    for kind in ("bank_and_bed_triangle_indices","flowing_water_triangle_indices"):
        for z in (28,29):
            west=edge_segments(chunks[1,z],kind,0,20000)
            east=edge_segments(chunks[2,z],kind,0,20000)
            assert west and west==east and all(count==1 for count in east.values())
        for x in (1,2):
            north=edge_segments(chunks[x,28],kind,2,290000)
            south=edge_segments(chunks[x,29],kind,2,290000)
            assert north and north==south and all(count==1 for count in south.values())
    ports=r["open_longitudinal_ports"]
    assert ports["inlet_source_record"][3:6]==r["active_source_edges"][0][:3]
    assert ports["outlet_source_record"][:3]==r["active_source_edges"][-1][3:6]
    for key in ("inlet_cross_section","outlet_cross_section"):
        profile=[tuple(map(F,v)) for v in ports[key]]
        assert all(profile[i][0]<profile[i+1][0] and profile[i][2]==profile[i+1][2]
                   for i in range(len(profile)-1))
        assert profile[0][1]>profile[1][1]==profile[4][1]<profile[5][1]
        assert profile[2][1]==profile[3][1]<profile[1][1]
    try:
        build(raw[:-1]+bytes([raw[-1]^1]))
    except ValueError as exc:
        assert str(exc)=="unexpected A03/A04 source archive"
    else:
        raise AssertionError("altered archive admitted")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    verify(p.parse_args().archive.read_bytes())
    print("actual source + successive downhill surfaces + exact four chunk seams PASS")
