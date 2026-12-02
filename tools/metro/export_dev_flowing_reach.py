"""East A03 authored stream reach, separate successor bed/flow geometry.

Builds only two connected source-owned reaches of a longer channel.  Open
ports bind the neighboring source records; this is not a closed world tile.
"""
import argparse
from fractions import Fraction as F
import io
from pathlib import Path
import zipfile

from export_dev_water_layer import ARCHIVE_SHA256, canonical, check, clip_axis, region_water, sha
from export_natural_support import area2, bbox, cross, clip
from survey_dev_east_crossings import footprint, overlap
from verify_seam_profile import Tile, TILE_STEP, coords

X = 20000
Z = (280000,290000,300000)
HALF_REPLACEMENT_CM = 400
STAGE_BELOW_SOURCE_CM = 165


def projected(seq):
    return [(v[0],v[2]) for v in seq]


def on_plane(vertices,p):
    xz=projected(vertices)
    den=cross(*xz)
    return sum(v[1]*cross(xz[i-2],xz[i-1],p) for i,v in enumerate(vertices))/F(den)


def source_triangles(tile,ring):
    x0,x1,z0,z1=bbox(ring)
    ox,oz=tile.origin
    step=TILE_STEP
    for j in range((z0-oz)//step,(z1-oz)//step+1):
        for i in range((x0-ox)//step,(x1-ox)//step+1):
            pos=[(ox+k*step,tile.cell(k,g)[0],oz+g*step)
                 for k,g in ((i,j),(i+1,j),(i,j+1),(i+1,j+1))]
            yield pos[:3]
            yield [pos[k] for k in (1,3,2)]


def extrusion_cut(tile, triangles):
    """Prove terrain overlay is never above old ground over its ENTIRE footprint."""
    maximum=F(0)
    for tri in triangles:
        ring=projected(tri)
        covered=F(0)
        for old in source_triangles(tile,ring):
            clipped=ring
            pts=projected(old)
            for a,b in zip(pts,pts[1:]+pts[:1]):
                clipped=clip(clipped,a,b)
                if not clipped:
                    break
            if len(clipped)<3 or not area2(clipped):
                continue
            covered+=area2(clipped)
            for p in clipped:
                d=on_plane(old,p)-on_plane(tri,p)
                check(d>=0,"cut profile would rise above untouched A03 terrain")
                maximum=max(maximum,d)
        check(covered==area2(ring),"incomplete source terrain under cut")
    return maximum


def exact_ground(tile,x,z):
    for tri in source_triangles(tile,[(x,z)]):
        p=projected(tri)
        if all(cross(a,b,(x,z))>=0 for a,b in zip(p,p[1:]+p[:1])):
            return on_plane(tri,(x,z))
    raise ValueError("outside source")


def encode(p):
    # JSON positions are exact rational centimeters, one fraction per axis.
    return list(map(str,p))


def water_covered(xyz, earth, water):
    for wd in water:
        tri=[xyz[k] for k in wd]
        ring=projected(tri)
        covered=F(0)
        interior=False
        for eb in earth:
            bottom=[xyz[k] for k in eb]
            poly=ring
            pts=projected(bottom)
            for a,b in zip(pts,pts[1:]+pts[:1]):
                poly=clip(poly,b,a)
                if not poly:
                    break
            if len(poly)<3 or not area2(poly):
                continue
            covered+=area2(poly)
            for p in poly:
                v=on_plane(tri,p)-on_plane(bottom,p)
                check(v>=0,"modeled stream leaks below cut")
                interior|=v>0
        check(interior and covered==area2(ring),"missing creek bed coverage")


def split_chunks(xyz, layers):
    # The centerline coincides with x=2 C1 seam. Clip exactly before quantization.
    receipts=[]
    totals={role:F(0) for role in layers}
    for cx in (1,2):
        for cz in (28,29):
            pts=[]
            lookup={}
            clipped={role:[] for role in layers}
            for role,indices in layers.items():
                for indices3 in indices:
                    src=[xyz[i] for i in indices3]
                    p=projected(src)
                    for ax,n in enumerate((cx,cz)):
                        p=clip_axis(p,ax,n*TILE_STEP,1)
                        p=clip_axis(p,ax,(n+1)*TILE_STEP,-1)
                    if len(p)<3 or not area2(p):
                        continue
                    for i in range(1,len(p)-1):
                        tri=[p[0],p[i],p[i+1]]
                        a=area2(tri)
                        if not a:
                            continue
                        totals[role]+=a
                        ix=[]
                        for x,z in tri:
                            v=(x,on_plane(src,(x,z)),z)
                            if v not in lookup:
                                lookup[v]=len(pts)
                                pts.append(v)
                            ix.append(lookup[v])
                        clipped[role].append(ix)
            receipts.append(dict(chunk_xz=[cx,cz],positions_rational_xyz_cm=[encode(p) for p in pts],**clipped))
    for role,indices in layers.items():
        check(totals[role]==sum(area2(projected([xyz[k] for k in t])) for t in indices),
              "chunk clipping lost or duplicated reach area")
    return receipts


def build(raw):
    standing,edges,lineage=region_water(raw,0,0)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows=[s.split("\t") for s in archive.read("0_0/metro.tsv").decode().splitlines()]
        tile=Tile(archive.read("0_0/nature.bin"),rows[0])
    bound={e[2]:e for e in edges if e[0]==X and e[2] in (Z[0]-TILE_STEP,*Z)}
    check(len(bound)==4 and all(e[3]==X and e[5]==z+TILE_STEP and e[8]==2 and e[9]==0
                                for z,e in bound.items()),"unavailable exact straight stream reach or continuation")
    check(all(bound[z][3:6]==bound[z+TILE_STEP][:3] and bound[z][7]<=bound[z+TILE_STEP][7]
              for z in (Z[0]-TILE_STEP,*Z[:-1])),"discontinuous source discharge chain")
    check(all(sum(1 for e in edges if e[3:6]==bound[z][:3])==1 for z in Z),
          "untreated tributary at interior cross-section or port")
    for e in bound.values():
        for px,h,pz in (e[:3],e[3:6]):
            ground,_,_,_,_=tile.cell(px//TILE_STEP,pz//TILE_STEP)
            check(ground==h,"misbound source centerline elevation")
    w=HALF_REPLACEMENT_CM
    outline=footprint((X,Z[0]),(X,Z[-1]),w)
    parcels=[[coords(v) for v in r[7].split(";")] for r in rows if r[0]=="L"]
    roads=[footprint(*(coords(v) for v in r[5].split(";")),int(r[4])//2) for r in rows if r[0]=="S"]
    check(not any(overlap(outline,p) for p in parcels+roads+[list(f[0]) for f in standing]),
          "stream overlay overlaps lots, streets, or source standing water")
    sections=[]
    # These stations include source triangulation breaklines at the two fixed outer banks.
    for z in sorted(set(Z)|{a+b for a in Z for b in (-w,w) if Z[0]<a+b<Z[-1]}):
        a,b=(z//TILE_STEP)*TILE_STEP,(z//TILE_STEP+1)*TILE_STEP
        ea=bound[a]
        eb=bound[b] if b in bound else None
        t=F(z-a,TILE_STEP)
        check(t==0 or eb is not None,"missing interpolation source")
        width=F(ea[6]*(1-t)+(eb[6]*t if eb else 0),2)
        depth=ea[7]//8+45
        if eb:
            depth=F(depth*(1-t)+(eb[7]//8+45)*t)
        stage=F(ea[1]*(1-t)+ea[4]*t)-STAGE_BELOW_SOURCE_CM
        bed=width*F(3,5)
        left,right=exact_ground(tile,X-w,z),exact_ground(tile,X+w,z)
        check(min(left,right)-stage>=75 and 0<bed<width<w,"insufficient natural rim or invalid bed")
        sections.append([(X-w,left,z),(X-width,stage,z),(X-bed,stage-depth,z),
                         (X+bed,stage-depth,z),(X+width,stage,z),(X+w,right,z)])
    for a,b in zip(sections,sections[1:]):
        check(a[1][1]>b[1][1] and a[2][1]>b[2][1],"modeled water or bed reverses downstream")
    xyz=[p for section in sections for p in section]
    earth=[]
    water=[]
    for i in range(len(sections)-1):
        a,b=i*6,(i+1)*6
        for j in range(5):
            earth += [[a+j,b+j,a+j+1],[a+j+1,b+j,b+j+1]]
        water += [[a+1,b+1,a+4],[a+4,b+1,b+4]]
    check(all(cross(*projected([xyz[k] for k in t]))<0 for t in earth+water),"invalid winding or zero face")
    water_covered(xyz,earth,water)
    packets=split_chunks(xyz,{"bank_and_bed_triangle_indices":earth,"flowing_water_triangle_indices":water})
    maximum=extrusion_cut(tile,[[xyz[k] for k in t] for t in earth])
    result=dict(schema="STRATA_DEV_FLOWING_REACH_CUT_V1",archive_sha256=ARCHIVE_SHA256,**lineage,
                mode="source-guided engineered channel; not an original terrain feature",
                source_channel_records=[bound[z] for z in sorted(bound)],
                active_source_edges=[bound[z] for z in Z[:-1]],
                positions_rational_xyz_cm=[encode(p) for p in xyz],
                bank_and_bed_triangle_indices=earth,flowing_water_triangle_indices=water,
                chunks=packets,reach_support_strip_xz_cm=[encode(p) for p in outline],
                open_longitudinal_ports=dict(inlet_source_record=bound[Z[0]-TILE_STEP],
                                             outlet_source_record=bound[Z[-1]],
                                             inlet_cross_section=[encode(p) for p in sections[0]],
                                             outlet_cross_section=[encode(p) for p in sections[-1]]),
                original_ground_overwrites_on_admission=True,old_terrain_bytes_changed=False,
                absolute_cut_max_cm=str(maximum),checked_lots=len(parcels),checked_road_strips=len(roads),
                flow_accumulation_units_are_source_proxy_only=True,physical_discharge_or_flood_model_admitted=False,
                pending=["replace only intersecting ground surface transactionally",
                         "continue both open ports with matching sections before gameplay",
                         "define successor C1 carry and A07 collision; no canonical 004 change"],
                physics_admitted=False)
    return {**result,"content_sha256":sha(b"STRATA/A03/flowing-reach-cut-v1\0"+canonical(result))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    print(canonical(build(p.parse_args().archive.read_bytes())).decode())
