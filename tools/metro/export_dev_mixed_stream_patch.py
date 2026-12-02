"""Exact mixed-source A03 stream replacement bundle, not C1/A07 admission."""
import argparse
from collections import Counter
from fractions import Fraction as F
import io
import json
from pathlib import Path
import zipfile

from export_dev_flowing_reach import (
    HALF_REPLACEMENT_CM, X, Z, build as reach, encode, exact_ground, on_plane,
    projected, source_triangles,
)
from export_dev_terrain_c1 import coarse_grid
from export_dev_water_layer import ARCHIVE_SHA256, canonical, check, region_water, sha
from survey_dev_east_crossings import footprint, overlap
from verify_seam_profile import Tile, TILE_STEP, coords
from export_natural_support import area2, cross, clip

SCHEMA="STRATA_DEV_MIXED_STREAM_PATCH_V1"
BANK_X=19000
BANK_Z=(281000,299000)
BANK_HALF_WIDTH=100
SCREEN_MAX_SLOPE_PM=100
KEYS=((1,28),(1,29),(2,28),(2,29))
DOMAIN=b"STRATA/A03/mixed-stream-patch-dev1\0"


def coord_ring(x,z,X,Z):
    return [(x,z),(X,z),(X,Z),(x,Z)]


def inside(poly,tri):
    for a,b in zip(tri,tri[1:]+tri[:1]):
        poly=clip(poly,a,b)
        if not poly:
            return []
    return poly


def retain(tile,cx,cz,stations):
    """Retained unquantized A03 faces in the same patch: no raised or new ground."""
    seam = X-HALF_REPLACEMENT_CM if cx==1 else X+HALF_REPLACEMENT_CM
    xlo,xhi=(cx*TILE_STEP,seam) if cx==1 else (seam,(cx+1)*TILE_STEP)
    zlo,zhi=cz*TILE_STEP,(cz+1)*TILE_STEP
    raw=list(source_triangles(tile,[(xlo,zlo),(xhi,zhi)]))
    bounds=[z for z in stations if zlo<=z<=zhi]
    faces=[]
    for a,b in zip(bounds,bounds[1:]):
        ring=coord_ring(xlo,a,xhi,b)
        for t in raw:
            sub=inside(ring,projected(t))
            if len(sub)<3 or not area2(sub):
                continue
            sub.reverse()
            for i in range(1,len(sub)-1):
                p=[sub[0],sub[i],sub[i+1]]
                if area2(p):
                    faces.append([(x,on_plane(t,(x,z)),z) for x,z in p])
    check(sum(area2(projected(f)) for f in faces)==2*(xhi-xlo)*(zhi-zlo),
          "retained source coverage mismatch")
    return faces


def mesh(retained,old):
    vertices=[tuple(map(F,p)) for p in old["positions_rational_xyz_cm"]]
    where={v:i for i,v in enumerate(vertices)}
    out=[]
    for tri in retained:
        ids=[]
        for p in tri:
            if p not in where:
                where[p]=len(vertices)
                vertices.append(p)
            ids.append(where[p])
        out.append(ids)
    earth=out+old["bank_and_bed_triangle_indices"]
    water=old["flowing_water_triangle_indices"]
    for tri in earth+water:
        check(cross(*projected([vertices[i] for i in tri]))<0,"invalid source patch winding")
    return dict(chunk_xz=old["chunk_xz"],positions_rational_xyz_cm=[encode(p) for p in vertices],
                terrain_triangles=earth,flowing_water_triangles=water,retained_face_count=len(out))


def edges(vertices,triangles,axis,v):
    counts=Counter()
    for tri in triangles:
        p=[vertices[i] for i in tri]
        for a,b in zip(p,p[1:]+p[:1]):
            if a[axis]==b[axis]==v:
                counts[tuple(sorted((a,b)))]+=1
    return counts


def check_seams(patches):
    data={tuple(p["chunk_xz"]):(p,[tuple(map(F,v)) for v in p["positions_rational_xyz_cm"]]) for p in patches}
    for cx,cz in KEYS:
        p,v=data[cx,cz]
        xs=cx*TILE_STEP
        zs=cz*TILE_STEP
        for axis,seam,n in ((0,xs,(cx-1,cz)),(2,zs,(cx,cz-1))):
            if n not in data:
                continue
            q,u=data[n]
            for f in ("terrain_triangles","flowing_water_triangles"):
                a,b=edges(v,p[f],axis,seam),edges(u,q[f],axis,seam)
                check(a and a==b and set(a.values())=={1},"packet-to-packet seam mismatch")
        t=p["terrain_triangles"]
        j=p["retained_face_count"]
        x=X-HALF_REPLACEMENT_CM if cx==1 else X+HALF_REPLACEMENT_CM
        rim=edges(v,t[:j],0,x)
        check(rim and rim==edges(v,t[j:],0,x) and set(rim.values())=={1},
              "old natural shoulder does not exactly meet engineered bank")


def bank_control(tile,edges_all,standing,rows):
    u,v=BANK_Z
    ring=coord_ring(BANK_X-BANK_HALF_WIDTH,u,BANK_X+BANK_HALF_WIDTH,v)
    wetlands=[list(t) for t,_,_ in standing]
    for e in edges_all:
        p,q=tuple(e[:3:2]),tuple(e[3:6:2])
        wetlands.append(footprint(p,q,(e[6]+1)//2+BANK_HALF_WIDTH))
    lots=[[coords(x) for x in r[7].split(";")] for r in rows if r[0]=="L"]
    road=[footprint(*(coords(t) for t in r[5].split(";")),int(r[4])//2) for r in rows if r[0]=="S"]
    check(not any(overlap(ring,b) for b in wetlands+lots+road),"bank control intersects constrained surface")
    total=F(0)
    slope2=F(0)
    for tri in source_triangles(tile,ring):
        q=inside(ring,projected(tri))
        if not q or not area2(q):
            continue
        total+=area2(q)
        x,z=q[0]
        y=on_plane(tri,(x,z))
        dx=on_plane(tri,(x+1,z))-y
        dz=on_plane(tri,(x,z+1))-y
        slope2=max(slope2,(dx*dx+dz*dz)*10**6)
    check(total==2*(v-u)*2*BANK_HALF_WIDTH and slope2<=SCREEN_MAX_SLOPE_PM**2,
          "unsupported/steep source bank control")
    samples=[]
    for z in range(u,v+1,1000):
        samples.append(encode((BANK_X,exact_ground(tile,BANK_X,z),z)))
    return dict(source_geometry_slope_screen_pass=True,max_exact_slope_permille_squared=str(slope2),
                length_cm=v-u,nominal_width_cm=2*BANK_HALF_WIDTH,control_xyz_cm=samples,
                left_margin_from_cut_cm=(X-HALF_REPLACEMENT_CM)-(BANK_X+BANK_HALF_WIDTH),
                authored_centerline_and_standing_intersections=0,
                conservative_source_wet_mask_retained=True,
                existing_A10_route_connected=False,physics_admitted=False)


def build(raw):
    standing,edges_all,lineage=region_water(raw,0,0)
    s=reach(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows=[r.split("\t") for r in z.read("0_0/metro.tsv").decode().splitlines()]
        tile=Tile(z.read("0_0/nature.bin"),rows[0])
    stations=sorted({int(v[2]) for v in s["positions_rational_xyz_cm"]})
    patches=[]
    for old in s["chunks"]:
        x,z=old["chunk_xz"]
        p=mesh(retain(tile,x,z,stations),old)
        cell=[list(tile.cell(i,j)) for i,j in ((x,z),(x+1,z),(x,z+1),(x+1,z+1))]
        try:
            coarse_grid(tile,x,z)
        except ValueError as exc:
            check("water or unresolved source cell" in str(exc),"unexpected prior carrier failure")
        else:
            raise ValueError("unexpected dry C1 admission")
        p["exact_source_corner_record32_hex_NW_NE_SW_SE"]=[
            tile.raw[68+(41*j+i)*32:68+(41*j+i+1)*32].hex()
            for i,j in ((x,z),(x+1,z),(x,z+1),(x+1,z+1))]
        p["source_corner_height_water_flood_kind_flags_NW_NE_SW_SE"]=cell
        p["old_dry_C1_record_exists"]=False
        patches.append(dict(p,content_sha256=sha(DOMAIN+b"chunk\0"+canonical(p))))
    check_seams(patches)
    o=dict(schema=SCHEMA,archive_sha256=ARCHIVE_SHA256,**lineage,source_reach_sha256=s["content_sha256"],
           patches=patches,bank_control=bank_control(tile,edges_all,standing,rows),
           source_rect_chunk=[1,28,2,29],open_port_contract=s["open_longitudinal_ports"],
           import_contract="atomic 4-patch set; source-derived A03 mixed terrain, not a C1 dry-record overlay",
           topology="north/south openings must each meet a separately validated continuation, not a cap or teleport",
           conservative_wet_mask_waived=False,source_natural_record_bytes_changed=False,
           separate_existing_004_not_used=True,has_c1_successor_decoder=False,admitted_to_game=False)
    return dict(o,content_sha256=sha(DOMAIN+canonical(o)))


def unique_object(items):
    o=dict(items)
    check(len(o)==len(items),"duplicate stream packet object key")
    return o


def validate(raw,payload):
    # A self-consistent attacker-controlled digest is not source identity.
    check(len(payload)<=262144,"stream patch bundle too large")
    selected=json.loads(payload,object_pairs_hook=unique_object)
    expected=build(raw)
    check(isinstance(selected,dict) and canonical(selected)==canonical(expected),
          "stale, partial, substituted or unverified stream patch bundle")
    return dict(schema=SCHEMA,exact_source_import_pass=True,only_accept_as_staged_geometry=True,
                admitted_to_game=False,content_sha256=selected["content_sha256"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--verify",type=Path)
    a=p.parse_args()
    raw=a.archive.read_bytes()
    print(canonical(validate(raw,a.verify.read_bytes()) if a.verify else build(raw)).decode())
