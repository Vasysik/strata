"""Rendering-only exact original A03 paving for the AGW1 signed northern route."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

from audit_dev_one_world import (
    ARCHIVE, ASSIGN, CARRIER, CUT, LOWER, PLAN, ROAD_PIN, UPPER, WORLD,
    authoritative_shortest, bbox, fast_intersects,
)
from export_dev_exteriors import canonical, digest
from export_dev_local_alignment import Source, hull, positive, swept
from export_dev_rational_street import (
    build as prior_street, ground, proof_triangle, subtract, tessellate, union_parts,
)
from export_natural_support import area2
from verify_seam_approaches import require
from verify_seam_profile import coords

PRE="5b99a51bc004fe5fd94f3b5efa53c172b3810c92349c9ba4c7254c83e627bb67"
HILL="dd6356429b38b57db5fbaf5bd021a20066ab4e176dfba966193bfaece46a0623"
SCHEMA="STRATA_A00_DEV_AGW1_NORTH_PAVING_V1"
ASPHALT="weathered-asphalt-authored-north-v1"
JOIN="worn-asphalt-authored-junction-v1"
LIMIT=[(-110000,40000),(-70000,40000),(-70000,60000),(-110000,60000)]


def sha(v): return hashlib.sha256(v).hexdigest()


def normal(a,b):
    dx,dz=b[0]-a[0],b[1]-a[1]
    # Strict conservative rational perpendicular. Never exceed nominal
    # source half-width on a diagonal; error < 1e-6 cm here.
    squared=(dx*dx+dz*dz)*10**12
    n=math.isqrt(squared)
    require(n>0,"zero length authored road")
    length=Fraction(n+(n*n!=squared),10**6)
    return Fraction(-dz,length),Fraction(dx,length)


def offsets(p,n,h):
    return [(p[0]+s*h*n[0],p[1]+s*h*n[1]) for s in (-1,1)]


def cross_section(a,b,n,half):
    return hull(offsets(a,n,half)+offsets(b,n,half))


def uncovered(poly,parts):
    remaining=[poly]
    r=bbox(poly)
    for _,q in parts:
        if not fast_intersects(r,bbox(q)):continue
        remaining=[v for p in remaining for v in (subtract(p,q) if positive(p,q) else [p])]
        if not remaining:break
    return sum(area2(p) for p in remaining)


def restrict(poly):
    return proof_triangle(poly,LIMIT)


def no_overlap(parts,other,why):
    po=[(bbox(poly),poly) for poly in other]
    for _,a in parts:
        ba=bbox(a)
        for bb,b in po:
            require(not (fast_intersects(ba,bb) and positive(a,b)),why)


def build(raw,assign,cohort,carrier_bytes,manifest_bytes):
    require([sha(v) for v in (raw,assign,carrier_bytes,manifest_bytes.rstrip(b"\n"))]==
            [ARCHIVE,ASSIGN,CARRIER,PRE],"untrusted source route/terrain input")
    pre=json.loads(manifest_bytes)
    carrier=json.loads(carrier_bytes)
    require(carrier["experimental_source_world_id"]==WORLD and pre["source_planning_context"]==PLAN,
            "foreign C1/planning source")
    require({tuple(i["chunk"]) for i in carrier["chunks"]}=={(x,z) for x in range(-11,-7) for z in (4,5)},
            "unexpected inherited coverage rectangle")
    hill=pre["placement"]["HCL1_source"]
    require([hill["cut_sha256"],hill["lower_sha256"],hill["upper_sha256"]]==[CUT,LOWER,UPPER],
            "wrong protected HCL1 source")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows=[r.split("\t") for r in archive.read("-1_0/metro.tsv").decode().splitlines()]
    streets,authored,_=authoritative_shortest(rows)
    witness=pre["HEN3_to_HCL1_witness"]
    require(len(witness)==len(authored)-1==12 and
            [l["authored_street_id"] for l in witness]==[key for _,key in authored[1:]],
            "not the proven original 12 signed streets")
    source=Source(raw,(-1,0),(0,0))
    points=[p for p,_ in authored]
    # Add two audited 1.20m cap continuations along the first/last original
    # authored straight streets. The one-centimeter HEN3 spawn offset and
    # seated footprint at HCL1 must not stand half on/half off a final edge.
    require(points[1][0]==points[0][0] and points[-2][0]==points[-1][0],
            "cap extension no longer on axis-aligned native road")
    points[0]=(points[0][0],points[0][1]-120)
    points[-1]=(points[-1][0],points[-1][1]-120)
    cuts=[]
    slabs=[]
    refs=[]
    material=[]
    for i,(a,b,(_,id)) in enumerate(zip(points,points[1:],authored[1:])):
        sr,ss,full=streets[id]
        require(full in (500,800),"refuse unrecorded source width")
        for p in (a,b):
            require((ss[0]-sr[0])*(p[1]-sr[1])==(ss[1]-sr[1])*(p[0]-sr[0]) and
                    min(sr[0],ss[0])<=p[0]<=max(sr[0],ss[0]) and
                    min(sr[1],ss[1])<=p[1]<=max(sr[1],ss[1]),
                    "start/end extent leaves exact authored street")
        n=normal(a,b)
        axis=(b[0]-a[0],b[1]-a[1])
        p=cross_section(a,b,n,full//2)
        q=restrict(p)
        require(q,"authored road away from inherited dry coverage")
        # Conservative full surface checks, not just witness strip samples.
        ground(source,q,[axis])
        material.append((ASPHALT,q))
        refs.append((n,full//2,axis))
        slabs.append({"source_street_id":id,"source_width_cm":full,"exact_start_xz_cm":a,"exact_end_xz_cm":b,
                      "coverage_cropped":area2(p)!=area2(q),
                      "covered_projected_area_cm2":str(Fraction(area2(q),2))})
        if area2(p)!=area2(q):cuts.append(i)
    for i,p in enumerate(points[1:-1]):
        n,w,axis=refs[i]
        nn,ww,other=refs[i+1]
        # Bevel joining only the two original half widths, no widening of
        # native cross-section to an invented style or sidewalk.
        poly=hull(offsets(p,n,w)+offsets(p,nn,ww)+[p])
        if len(poly)<3 or area2(poly)==0:continue
        q=restrict(poly)
        if not q:continue
        ground(source,q,[axis,other])
        material.append((JOIN,q))
    parts=union_parts(material)
    for row in witness:
        a,b=tuple(row["a_xz_cm"]),tuple(row["b_xz_cm"])
        require(uncovered(swept(a,b,60),parts)==0,"signed 1.20m AGW1 width not fully painted")
    old=prior_street(raw,assign,cohort)
    require(sha(canonical(old))==ROAD_PIN,"superseded west pavement source")
    old_points=[(Fraction(x),Fraction(z)) for x,_,z in old["positions_xyz_rational_cm"]]
    no_overlap(parts,[[old_points[i],old_points[j],old_points[k]] for i,j,k,_ in old["triangles_with_material"]],
               "duplicate existing pavement area")
    # Whole authentic HCL1 authored lot protects all lower/upper+stoop
    # geometry, which exact coexistence preflight already checked fits it.
    source_lot=next(list(map(coords,l[7].split(";"))) for l in rows if l[0]=="L" and l[2]==HILL)
    no_overlap(parts,[source_lot],"north paving intrudes into HCL1 cut or housing")
    patches=[]
    for tag,p in parts:
        # The real per-segment grade was tested prior to union. This step
        # just copies the restricted polygons to the same A03 triangles.
        patches.extend((tag,block,*arg) for block,*arg in ground(source,p,[]))
    vertices,triangles,proof=tessellate(patches)
    result={"schema":SCHEMA,"render_only":True,"physical_colliders_added":0,"terrain_records_changed":False,
            "position_encoding":"XYZ signed exact rational centimeters, strings with denominator when necessary",
            "source_archive_sha256":ARCHIVE,"source_carrier_raw_sha256":CARRIER,"planning_context":PLAN,
            "terrain_source_world_id":WORLD,"source_AGW1_spatial_preflight_raw_sha256":PRE,
            "preserved_existing_pavement_sha256":ROAD_PIN,"preserved_cut_sha256":CUT,
            "source_nature_original_sha256":source.tiles[(-1,0)].sha,
            "original_source_streets":slabs,"north_C1_clip_z_cm":60000,
            "coverage_cropped_segment_ordinals":cuts,
            "active_route_world_xz_cm":[witness[0]["a_xz_cm"],*[r["b_xz_cm"] for r in witness]],
            "scope":"entire validated northern AGW1 route only; no short unpaved gap, right-of-way edits or altered player path",
            "positions_xyz_rational_cm":vertices,"triangles_with_material":triangles,
            "topology":proof,"materials":dict(Counter(t[3] for t in triangles))}
    result["content_sha256"]=digest(b"STRATA/a00-agw1-north-paving/v1",result)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","assignments","cohort","carrier","preflight"):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    print(canonical(build(*(getattr(a,n).read_bytes() for n in ("archive","assignments","cohort","carrier","preflight")))).decode())
