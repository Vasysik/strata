#!/usr/bin/env python3
"""Verify the frozen, tested dry AGW2-to-WPD1 connector against original sources."""
import base64
from collections import defaultdict, deque
import hashlib
import json
from pathlib import Path
import math
import struct
import sys
import zipfile

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def point(s):
    return tuple(map(int, s.split(",")))

def pairwise(items):
    return zip(items, items[1:])

def dist2_seg(a, b, p):
    ux, uz = b[0]-a[0], b[1]-a[1]
    dx, dz = p[0]-a[0], p[1]-a[1]
    t = min(1, max(0, (dx*ux+dz*uz)/(ux*ux+uz*uz)))
    return (dx-t*ux)**2+(dz-t*uz)**2

def supports(p, cell):
    x,z = p
    c,r = map(int, cell.split(","))
    return c*10000<=x<=(c+1)*10000 and r*10000<=z<=(r+1)*10000

def validate(f, source, dry, pond):
    assert f["schema"]=="STRATA_DEV_AGW2_WPD1_DRY_HANDOFF_V1" and f["public_or_live_game"] is False
    assert (sha(source.read_bytes()),sha(dry.read_bytes()),sha(pond.read_bytes())) == (
        "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17",
        "67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c",
        "e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03")
    assert (sha(source.read_bytes()),sha(dry.read_bytes()),sha(pond.read_bytes())) == tuple(
        f[k] for k in ("source_archive_sha256","c1_carrier_sha256","pond_raw_sha256"))
    p=json.loads(pond.read_bytes())
    d=json.loads(dry.read_bytes())
    assert p["content_sha256"]==f["pond_content_sha256"] and p["admitted_to_game"] is False
    t={}
    for q in d["chunks"]:
        raw=base64.b64decode(q["record_b64"], validate=True)
        assert len(raw)==1057 and sha(raw)==q["raw_sha256"]
        assert list(struct.unpack_from("<qq",raw,34))==q["chunk"]
        t[tuple(q["chunk"])]=(q,struct.unpack_from("<121q",raw,87))
    mixed={tuple(q["chunk_xz"]):q for q in p["mixed_chunks"]}
    assert sorted(mixed)==list(map(tuple,f["distinct_mixed_keys"]))
    assert not set(mixed)&set(t)
    for seam in p["dry_seam_witnesses"]:
        od, y=t[tuple(seam["dry_chunk_xz"])]
        q=mixed[tuple(seam["mixed_chunk_xz"])]
        assert list(y[:11])==seam["exact_shared_heights_cm"]==q["surface_y_cm_row_major"][-11:]
        assert od["raw_sha256"]==seam["original_dry_C1_raw_sha256"]
        assert od["c1_record_hash"]==seam["original_dry_C1_record_hash"]
        assert tuple(seam["dry_chunk_xz"]) in [tuple(map(int,v.split(","))) for v in f["c1_windows"]["-10"]]
    with zipfile.ZipFile(source) as z:
        rows=[l.split("\t") for l in z.read("-1_0/metro.tsv").decode().splitlines()]
        assert "-1_-1/nature.bin" not in z.namelist()
    roads={r[2]:(tuple(map(point,r[5].split(";"))),int(r[4])) for r in rows if r[:2]==["S","1"]}
    legs=f["original_dry_legs_from_tower_cm"]
    assert legs==p["authored_route_from_tower_street"]["directed_street_legs"]
    assert len(legs)==13 and legs[0][0]==[-96250,45000] and legs[-1][1]==[-90000,40000]
    assert all(x[1]==y[0] for x,y in pairwise(legs))
    for i,(a,b,k) in enumerate(legs):
        ends,width=roads[k]
        assert width>=500
        if not i:
            assert dist2_seg(*ends,a)==0 and tuple(b) in ends
        else:
            assert set(ends)=={tuple(a),tuple(b)}
    assert f["orig_street_min_full_width_cm"]==min(roads[k][1] for a,b,k in legs)
    assert f["orig_street_total_plan_m_floor"]==sum(
        math.isqrt(10000*sum((x-y)**2 for x,y in zip(a,b))) for a,b,k in legs)/10000

    # Read geometry at every transfer on its exact authored street. The current dry C range cannot
    # cover a foot hull centered at x=-900, so use the adjacent accepted D closure twice.
    spans={-12:(-110000,-100000),-11:(-102000,-97000),-10:(-98000,-90000),-9:(-91000,-70000)}
    wanted=[(-10,-11,-97500,45000),(-11,-12,-101000,46000),(-12,-11,-101000,49000),
            (-11,-10,-97500,50000),(-10,-9,-90500,45500),(-9,-10,-90500,45000)]
    for k,key in enumerate(("actual_proof_commands_from_tower_cm","actual_proof_commands_return_cm")):
        w=-10; actual=[]
        for x,z,target in f[key]:
            assert min(dist2_seg(a,b,(x,z)) for a,b,_ in legs) <= 38**2, ((x,z),key)
            assert all(math.isfinite(n) for n in (x,z))
            assert spans[w][0]+35<=x<=spans[w][1]-35
            assert 40035<=z<=59965
            assert any(supports((x,z), c) for c in f["c1_windows"][str(w)])
            if target is not None:
                assert spans[target][0]+35<=x<=spans[target][1]-35
                assert any(supports((x,z), c) for c in set(f["c1_windows"][str(w)])&set(f["c1_windows"][str(target)]))
                assert min(dist2_seg(a,b,(x,z)) for a,b,_ in legs)==0
                actual.append((w,target,x,z)); w=target
        assert w==-10
        assert actual==(wanted if not k else [(b,a,x,z) for a,b,x,z in reversed(wanted)])
    assert f["dry_shared_center_safe_rect_xz_cm"]==[-92469,40035,-90035,40049]
    lo,z0,hi,z1=f["dry_shared_center_safe_rect_xz_cm"]; x,z=f["chosen_overlap_target_xz_cm"]
    assert lo<x<hi and z0<z<z1
    assert f["actual_proof_commands_from_tower_cm"][-1]==[x,z,None]
    assert f["look_water_xyz_cm"]==list(map(int,p["natural_approach"]["source_water_look_xyz_cm"]))

    # Context-only blocker: restricting existing source graph to C's nominal X span gives no route
    # from tower frontage to the WPD1 final street segment start. This is not a no-way-between-tiles proof.
    graph=defaultdict(set)
    start=(-96250,45000); goal=(-92500,40000)
    for k,(ends,_) in roads.items():
        a,b=ends
        assert a!=b
        seg=[(a,b)] if k!=legs[0][2] else [(a,start),(start,b)]
        for u,v in seg:
            if all(-98000<=x<=-90000 and 40000<=z<=60000 for x,z in (u,v)):
                graph[u].add(v); graph[v].add(u)
    visited={start}; q=deque([start])
    while q:
        u=q.popleft()
        for v in graph[u]-visited:
            visited.add(v);q.append(v)
    assert goal not in visited

if __name__=="__main__":
    f, source, dry, pond=map(Path,sys.argv[1:])
    fixture=json.loads(f.read_bytes())
    validate(fixture,source,dry,pond)
    fixture["actual_proof_commands_from_tower_cm"][1][1]+=100
    try:
        validate(fixture,source,dry,pond)
    except AssertionError:
        pass
    else:
        raise AssertionError("off-source new handoff accepted")
    print("PASS exact #47 authored 13-edge route, dry seams, six forward/six reverse gates and refusal of displaced gate")
