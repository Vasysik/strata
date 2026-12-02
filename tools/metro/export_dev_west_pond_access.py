"""An authentic West standing-water approach, staged only, using existing dry C1 seams."""
import argparse
import base64
from collections import defaultdict
from fractions import Fraction as F
import heapq
import io
import json
from itertools import combinations
import math
from pathlib import Path
import struct
import zipfile

from export_dev_water_layer import ARCHIVE_SHA256, canonical, check, project, region_water, sha
from export_dev_flowing_reach import exact_ground, on_plane, projected, source_triangles
from export_dev_terrain_c1 import CHUNK_CM, STEP_CM, coarse_grid
from export_natural_support import area2, clip, cross, support
from survey_dev_east_crossings import footprint, overlap
from verify_seam_profile import Tile, coords

SCHEMA="STRATA_DEV_WEST_POND_ACCESS_V1"
DOMAIN=b"STRATA/A03/west-pond-access-dev1\0"
CARRIER="67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c"
START=(-96250,45000)
ENTRY=(-90000,40000)
VIEW=(-90000,31500)
LOOK=(-90000,30150)
W_LEVEL=75598
X=(-10,-9)
ZS=range(4)


def xyz(xz,y):
    return [str(xz[0]),str(y),str(xz[1])]


def graph_path(rows):
    g=defaultdict(list)
    for r in rows:
        if r[0]!="S" or r[1]!="1":
            continue
        a,b=[coords(p) for p in r[5].split(";")]
        if not all(-110000<=x<=-70000 and 40000<=z<=60000 for x,z in (a,b)):
            continue
        if r[2].startswith("7af1059703"):
            check(START[1]==a[1]==b[1] and min(a[0],b[0])<START[0]<max(a[0],b[0]),
                  "known frontage crossing not on exact original street")
            spans=[(a,START),(START,b)]
        else:
            spans=[(a,b)]
        for p,q in spans:
            k=math.isqrt(sum((a-b)**2 for a,b in zip(p,q))*10000)
            g[p].append((q,k,r[2]))
            g[q].append((p,k,r[2]))
    queue=[(0,START,[])]
    visited=set()
    while queue:
        d,p,path=heapq.heappop(queue)
        if p in visited:
            continue
        visited.add(p)
        if p==ENTRY:
            return d,path
        for q,k,r in sorted(g[p]):
            if q not in visited:
                heapq.heappush(queue,(d+k,q,path+[(p,q,r)]))
    raise ValueError("unconnected actual source street access")


def connected_water(waters):
    adjacency=defaultdict(set)
    def keys(p,y,k):
        return [(y,k,*sorted((u,v))) for u,v in combinations(p,2)]
    for i,(p,y,k) in enumerate(waters):
        for key in keys(p,y,k):
            adjacency[key].add(i)
    seeds=[i for i,(p,y,k) in enumerate(waters) if y==W_LEVEL and k==4 and (-90000,30000) in p]
    check(bool(seeds),"original pool shoulder missing")
    pending=list(seeds)
    seen=set(seeds)
    while pending:
        i=pending.pop()
        for key in keys(*waters[i]):
            extra=adjacency[key]-seen
            pending.extend(extra)
            seen.update(extra)
    return [waters[i] for i in sorted(seen)]


def section_sample(tile,cx,cz):
    # Identical quantization rule to existing dry DEV C1 carrier. The mixed
    # primitive is a different schema and never calls encode_record/manifest.
    corners=[tile.cell(cx%40+i,cz%40+j) for i,j in ((0,0),(1,0),(0,1),(1,1))]
    a,b,c,d=[v[0] for v in corners]
    samples=[]
    max_rem=0
    for z in range(0,CHUNK_CM+1,STEP_CM):
        for x in range(0,CHUNK_CM+1,STEP_CM):
            y=(a*(CHUNK_CM-x-z)+b*x+c*z if x+z<=CHUNK_CM else
               b*(CHUNK_CM-z)+c*(CHUNK_CM-x)+d*(x+z-CHUNK_CM))
            h,rem=divmod(y,CHUNK_CM)
            samples.append(h)
            max_rem=max(max_rem,rem)
    try:
        coarse_grid(tile,cx,cz)
    except ValueError as exc:
        check("water or unresolved source cell" in str(exc),"unexpected exact dry carrier denial")
    else:
        raise ValueError("expected mixed cell to fail prior dry C1 admission")
    return corners,samples,max_rem


def slopes(tile,ring):
    max_sq=F(0)
    covered=F(0)
    for old in source_triangles(tile,ring):
        patch=ring
        ts=projected(old)
        for a,b in zip(ts,ts[1:]+ts[:1]):
            patch=clip(patch,a,b)
            if not patch:
                break
        if not patch or not area2(patch):
            continue
        covered+=area2(patch)
        h=on_plane(old,(0,0))
        dx=on_plane(old,(1,0))-h
        dz=on_plane(old,(0,1))-h
        max_sq=max(max_sq,(dx*dx+dz*dz)*10**6)
    check(covered==area2(ring),"incomplete West walking corridor support")
    return max_sq


def dry_seam(p,record):
    raw=base64.b64decode(record["record_b64"],validate=True)
    cx,cz=p["chunk_xz"]
    check(len(raw)==1057 and sha(raw)==record["raw_sha256"] and struct.unpack_from("<qq",raw,34)==(cx,cz+1),
          "wrong original adjacent dry C1 record")
    a=struct.unpack_from("<121q",raw,87)[:11]
    b=tuple(p["surface_y_cm_row_major"][-11:])
    check(a==b,"mixed quantized seam disagrees with original dry C1 bytes")
    return dict(mixed_chunk_xz=[cx,cz],dry_chunk_xz=[cx,cz+1],original_dry_C1_raw_sha256=record["raw_sha256"],
                original_dry_C1_record_hash=record["c1_record_hash"],exact_shared_heights_cm=list(a))


def build(raw,carrier):
    check(sha(carrier)==CARRIER,"unverified dry playable-side carrier")
    dry=json.loads(carrier)
    check(dry["rect_chunk"]==[-11,4,-8,5] and dry["source_ZIP_sha256"]==ARCHIVE_SHA256,"wrong West predecessor")
    waters,channels,lineage=region_water(raw,-1,0)
    component=connected_water(waters)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check("-1_-1/nature.bin" not in z.namelist(),"verify Southern continuation before updating this scope")
        rows=[s.split("\t") for s in z.read("-1_0/metro.tsv").decode().splitlines()]
        tile=Tile(z.read("-1_0/nature.bin"),rows[0])
    hundredth_cm,path=graph_path(rows)
    check(path[-1][2].startswith("5dcd2bc00e") and path[-1][1]==ENTRY,"wrong authored edge at natural approach")
    corridor=footprint(ENTRY,VIEW,100)
    low,high,wet,_=support(tile,corridor)
    lots=[[coords(p) for p in r[7].split(";")] for r in rows if r[0]=="L"]
    check(not any(overlap(corridor,p) for p in lots+[list(p) for p,_,_ in waters]),
          "lot or actual standing water obstructs waypoint")
    check(not any(overlap(corridor,footprint(tuple(e[:3:2]),tuple(e[3:6:2]),(e[6]+1)//2))
                  for e in channels),"authored nominal channel footprint intersects viewpoint route")
    street_strips=[footprint(a,b,80) for a,b,_ in path]
    check(not any(overlap(s,p) for s in street_strips for p in lots+[list(p) for p,_,_ in waters]),
          "authored street walking strip blocked by a plot or actual standing water")
    street_slope=max(slopes(tile,s) for s in street_strips)
    check(street_slope<=100**2,"authored route exceeds natural candidate slope")
    slope=slopes(tile,corridor)
    check(wet and slope<=100**2,"expected authentic mixed masks and <=10% source grade")
    check(any(all(cross(a,b,LOOK)<=0 for a,b in zip(p,p[1:]+p[:1]))
              or all(cross(a,b,LOOK)>=0 for a,b in zip(p,p[1:]+p[:1])) for p,_,_ in component),
          "look target not in source water")
    eye=exact_ground(tile,*VIEW)+165
    # Along constant x at the A03 grid line, the surface is exactly affine
    # between these two z values. Both endpoint comparisons prove full line of sight.
    check(VIEW[0]==LOOK[0] and VIEW[0]%CHUNK_CM==0 and VIEW[1]//CHUNK_CM==LOOK[1]//CHUNK_CM
          and eye>exact_ground(tile,*VIEW) and W_LEVEL>exact_ground(tile,*LOOK),"water blocked by source terrain")
    all_records={tuple(r["chunk"]):r for r in dry["chunks"]}
    mixed={}
    maxq=0
    for x in X:
        for zz in ZS:
            corners,samples,rem=section_sample(tile,x,zz)
            maxq=max(rem,maxq)
            owned=[e for e in channels if (e[0]//CHUNK_CM,e[2]//CHUNK_CM)==(x,zz)]
            w=project(x,zz,-1,0,component,owned,lineage)
            p=dict(chunk_xz=[x,zz],source_corner_records32_hex_NW_NE_SW_SE=[
                tile.raw[68+(41*j+i)*32:68+(41*j+i+1)*32].hex()
                for i,j in ((x%40,zz),(x%40+1,zz),(x%40,zz+1),(x%40+1,zz+1))],
                   original_coarse_wet_height_water_flood_kind_flags=corners,
                   surface_y_cm_row_major=samples,water=w)
            mixed[x,zz]=dict(p,content_sha256=sha(DOMAIN+b"chunk\0"+canonical(p)))
    seams=[]
    for (x,z),p in mixed.items():
        a=p["surface_y_cm_row_major"]
        for nb,side_a,side_b in (((x-1,z),a[::11],slice(10,None,11)),
                                 ((x,z-1),a[:11],slice(-11,None))):
            if nb in mixed:
                check(side_a==mixed[nb]["surface_y_cm_row_major"][side_b],"mixed surface terrain crack")
        if z==3:
            seams.append(dry_seam(p,all_records[x,4]))
    north=max(z for p,_,_ in component for _,z in p)
    south=min(z for p,_,_ in component for _,z in p)
    check(30000<north<VIEW[1] and south==0,"unexpected exact visible water extent")
    check(sum(F(p["water"]["standing_water_area_cm2"]) for p in mixed.values())==
          sum(area2(list(p))/2 for p,_,_ in component),"source pond projected coverage incomplete")
    v=dict(schema=SCHEMA,archive_sha256=ARCHIVE_SHA256,**lineage,existing_dry_C1_carrier_sha256=CARRIER,
           active_natural_geometry="original A03 near cells; quantized from identical planes as old dry C1",
           surface_spacing_cm=STEP_CM,sample_layout="11x11, rows along +Z, columns along +X, same NE-SW 10m triangle diagonal as DEV terrain",
           max_natural_vertical_floor_error_cm=str(F(maxq,CHUNK_CM)),mixed_chunks=list(mixed.values()),
           dry_seam_witnesses=seams,southern_source_region_missing=[-1,-1],
           pool_north_shore_z_cm=str(north),pool_level_y_cm=W_LEVEL,pool_extent_open_at_source_south_boundary=True,
           south_boundary_type="missing adjacent authentic region, not a confirmed shoreline, do not insert dam/cap",
           nearest_pool_to_west_dry_boundary_cm=str(ENTRY[1]-north),
           authored_route_from_tower_street=dict(total_floor_per_segment_1_100_cm=hundredth_cm,
                                                directed_street_legs=path,support_strip_nominal_width_cm=160,
                                                natural_max_slope_permille_squared=str(street_slope),
                                                plot_and_visible_water_free_source_strip=True,
                                                runtime_clearance_verified=False),
           natural_approach=dict(entry_xyz_cm=xyz(ENTRY,exact_ground(tile,*ENTRY)),
               view_feet_xyz_cm=xyz(VIEW,exact_ground(tile,*VIEW)),view_eye_xyz_cm=xyz(VIEW,eye),
               source_water_look_xyz_cm=xyz(LOOK,W_LEVEL),
               plan_length_cm=ENTRY[1]-VIEW[1],width_cm=200,ground_extrema_cm=[str(low),str(high)],
               max_slope_permille_squared=str(slope),conservative_wet_retained=True,
               zero_source_standing_nominal_channels_or_lot_overlap=True,
               continuous_terrain_line_of_sight_pass=True),
           new_excavation=False,flowing_river_or_culvert_generated=False,
           old_dry_world_modified=False,admitted_to_game=False)
    return dict(v,content_sha256=sha(DOMAIN+canonical(v)))


def stage_validate(raw,carrier,data):
    check(len(data)<1000000,"oversize West pond preparation packet")
    original=build(raw,carrier)
    # Wire uses canonical encoding, so duplicates, prehashed substitutions and
    # ambiguous stale representations are rejected without parsing untrusted JSON.
    check(data==canonical(original),"stale, partial or modified West pond preparation packet")
    return dict(schema=SCHEMA,source_verified=True,scope="preparation_only",admitted_to_game=False,
                content_sha256=original["content_sha256"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("dry_carrier",type=Path)
    p.add_argument("--verify",type=Path)
    a=p.parse_args()
    args=(a.archive.read_bytes(),a.dry_carrier.read_bytes())
    print(canonical(stage_validate(*args,a.verify.read_bytes().removesuffix(b"\n")) if a.verify else build(*args)).decode())
