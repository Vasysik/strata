"""Produce a visibly distinct, noncanonical constructed subset from real #47 inputs.

This is a dev exterior mesh, not a finalized A05 plan, occupied building,
collision mesh, historical state event, or canonical replacement. No files
from an earlier city enter the generator.
"""
import argparse
import hashlib
import io
import json
import math
import zipfile
from pathlib import Path

from audit_lot_assignments import verify
from export_natural_support import emit, support
from export_neighborhood_intake import intake
from verify_seam_approaches import require
from verify_seam_profile import Tile


class BytesTable:
    def __init__(self, content):
        self.content = content

    def read_text(self):
        return self.content.decode()


def digest(scope, obj):
    return hashlib.sha256(scope + b"\0" + canonical(obj)).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def length(a, b):
    return math.isqrt(sum((x-y)**2 for x, y in zip(a,b)))


def road_access(tile, road, entrance, sill):
    distance = length(road, entrance)
    require(0 < distance <= 2000, "observed access outside proposal bounds")
    n = (distance+49)//50
    stats = []
    for i in range(n+1):
        p = [a + (b-a)*i//n for a,b in zip(road,entrance)]
        y, wet = tile.ground(*p)
        require(not wet, "observed access is wet or unresolved")
        stats.append((*p,y))
    max_grade = max((abs(a[2]-b[2])*1000 + max(1,length(a[:2],b[:2]))-1)//max(1,length(a[:2],b[:2]))
                    for a,b in zip(stats,stats[1:]))
    rise = sill-stats[-1][2]
    require(max_grade <= 250 and 0 <= rise <= 150, "observed access requires an engineered connection")
    return {"sampled_natural_max_grade_permille": max_grade, "sill_above_entrance_cm": rise,
            "foot_access_accepted": False}


def generate(site, receipt, tile):
    _, event, parcel, street, parent, district, epoch, use, pop, need, before, added, side, lo, hi, street_width = receipt
    require(parcel == site["parcel_id"] and street == site["street_id"]
            and use == site["organic_purpose"] and int(epoch) == site["parcel_birth_epoch"],
            "assignment does not bind selected parcel")
    require(int(before) < int(need) and int(added) == site["organic_capacity_raw"],
            "no observed unmet causal capacity")
    a,b,c,d = site["ordered_corners_xz_cm"]
    order = (a,b,c,d)
    require(900 <= min(length(a,b),length(a,d)) <= 4000, "site outside design grammar bounds")

    def local(u, v):
        require(0 <= u <= 1000 and 0 <= v <= 1000, "mesh left its source lot")
        weights = ((1000-u)*(1000-v),u*(1000-v),u*v,(1000-u)*v)
        return tuple(sum(p[k]*w for p,w in zip(order,weights))//1000000 for k in (0,1))

    inset = ((0,80),(1000,80),(1000,920),(0,920))
    footprint = [local(*p) for p in inset]
    floor_low,floor_high,wet,area2 = support(tile,footprint)
    require(not wet and floor_high-floor_low <= 120 and area2 > 0, "no exact dry natural footprint support")
    sill = math.ceil(floor_high) + 10
    access = road_access(tile, site["road_attachment_xz_cm"], site["entrance_xz_cm"], sill)
    width = length(a,b)
    depth = length(a,d)
    # Explicit dev assumptions, not A05 Brief claims: use workshop's observed
    # footprint for a high single hall, housing's raw person-demand for a
    # small walk-up, with nominal persons/floor inferred from gross area.
    if use == "housing":
        per_floor = max(4, width*depth//210000)
        levels = min(5,max(2,(int(added)+per_floor-1)//per_floor))
        height = levels*280
        grammar = "concrete-panel-walkup"
    else:
        require(use == "workshop", "no authored public-service grammar in this narrow model")
        levels, height, grammar = 1, 520, "concrete-workshop-raised-monitor"
    model = {
        "assignment_id": event, "parcel_id": parcel, "street_id": street,
        "source_epoch": int(epoch), "purpose": use, "raw_capacity_target": int(need),
        "raw_capacity_before": int(before), "raw_capacity_added": int(added),
        "decision": "dev_model_construct_exterior",
        "scope": "new dev construction model; not historical A04 construction or state",
        "source_nature_sha256": tile.sha, "engineered_foundation_accepted": False,
        "natural_footprint_extrema_cm": [str(floor_low),str(floor_high)],
        "footprint_xz_cm": footprint, "sill_cm": sill,
        "access": access, "levels": levels, "wall_height_cm": height,
        "grammar": grammar,
    }
    verts, faces = [], []

    def quad(points, pigment):
        require(len(set(points))==4, "collapsed exterior quad")
        i = len(verts)
        verts.extend(points)
        faces.extend(((i,i+1,i+2,pigment),(i,i+2,i+3,pigment)))

    def xyz(uv, y):
        x,z = local(*uv)
        return (x,z,y)

    def at(p,q,t):
        return tuple(a + (b-a)*t//1000 for a,b in zip(p,q))

    def wall(p,q,x0,x1,y0,y1,material):
        if x1>x0 and y1>y0:
            s,t = at(p,q,x0),at(p,q,x1)
            quad([xyz(s,y0),xyz(t,y0),xyz(t,y1),xyz(s,y1)],material)

    for face,(p,q) in enumerate(zip(inset,inset[1:]+inset[:1])):
        # Anchored variable skirt modeled only to visual ground samples;
        # it is not an engineered load-bearing or collision assertion.
        for i in range(10):
            s,t = at(p,q,i*100),at(p,q,(i+1)*100)
            ys = tile.ground(*local(*s))[0]
            yt = tile.ground(*local(*t))[0]
            quad([xyz(s,ys),xyz(t,yt),xyz(t,sill),xyz(s,sill)],"concrete-plinth")
        for floor in range(levels):
            y0 = sill+floor*280
            y1 = y0+(280 if use=="housing" else height)
            bays = 3 if face%2==0 else 2
            for i in range(bays):
                l,r = (i*1000)//bays,((i+1)*1000)//bays
                door = face==0 and floor==0 and i==bays//2
                bottom = y0 if door else y0+(85 if use=="housing" else 140)
                top = y0+(218 if use=="housing" else 390)
                c1,c2 = l+(r-l)//5,r-(r-l)//5
                wall(p,q,l,c1,y0,y1,"weathered-panel")
                wall(p,q,c2,r,y0,y1,"weathered-panel")
                wall(p,q,c1,c2,y0,bottom,"weathered-panel")
                wall(p,q,c1,c2,top,y1,"weathered-panel")
    top = sill+height
    quad([xyz(p,top) for p in inset],"flat-dark-roof")
    if use != "housing":
        monitor = ((260,350),(740,350),(740,650),(260,650))
        for p,q in zip(monitor,monitor[1:]+monitor[:1]):
            wall(p,q,0,1000,top,top+115,"workshop-roof-monitor")
        quad([xyz(p,top+115) for p in monitor],"flat-dark-roof")
    # Internal preview contract; coordinates are explicitly x,z,y.
    model["decision_id"] = digest(b"STRATA/a00-dev-exterior-decision/v1", model)
    return {"parcel_id": parcel, "decision": model, "positions_xzy_cm": verts,
            "triangles_with_material": faces, "draw_double_sided": True, "colliders": None}


def build(raw, assignment_bytes, region, district, radius, parcels=()):
    site_receipt = emit(raw,region,district,radius)
    selected = site_receipt["selected_for_actual_producer"]
    require(set(selected)=={"housing","service_or_workshop"}, "no real mixed dry subset")
    sites = [selected[k] for k in sorted(selected)]
    if parcels:
        actual = intake(raw,region,district,radius)
        indexed = {s["parcel_id"]:s for s in actual["sites"]}
        require(len(set(parcels)) == len(parcels) and all(p in indexed for p in parcels),
                "requested parcel is not admitted organic intake")
        sites = [indexed[p] for p in sorted(parcels)]
    require(sorted(s["organic_purpose"] for s in sites)==["housing","workshop"],
            "preview requires one housing and one actual workshop")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        prefix=f"{region[0]}_{region[1]}/"
        original=archive.read(prefix+"metro.tsv")
        tile=Tile(archive.read(prefix+"nature.bin"),original.decode().splitlines()[0].split("\t"))
    require(verify(BytesTable(original),BytesTable(assignment_bytes)) > 0,"missing observed assignments")
    assignments={r[2]:r for line in assignment_bytes.decode().splitlines()[1:] if (r:=line.split("\t"))}
    buildings=[generate(s,assignments[s["parcel_id"]],tile) for s in sites]
    out={"status":"computed_dev_exteriors_only","a05_admitted":False,"physics_accepted":False,
         "historical_state_simulated":False,"coordinate_order":"x,z,y; signed centimeters",
         "archive_sha256":site_receipt["archive_sha256"],"planning_context":site_receipt["planning_context"],
         "assignment_sha256":hashlib.sha256(assignment_bytes).hexdigest(),
         "buildings":buildings}
    out["content_sha256"]=digest(b"STRATA/a00-dev-exterior-package/v1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("rx",type=int)
    p.add_argument("rz",type=int)
    p.add_argument("district",type=int)
    p.add_argument("--radius-cm",type=int,default=18000)
    p.add_argument("--parcel",action="append",default=[])
    args=p.parse_args()
    print(canonical(build(args.archive.read_bytes(),args.assignments.read_bytes(),
                          (args.rx,args.rz),args.district,args.radius_cm,args.parcel)).decode())
