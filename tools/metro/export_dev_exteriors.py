"""Produce a visibly distinct, noncanonical constructed subset from real #47 inputs.

This is a dev exterior mesh, not a finalized A05 plan, occupied building,
admitted collision mesh, historical state event, or canonical replacement. No files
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

    def local_num(u, v):
        require(0 <= u <= 1000 and 0 <= v <= 1000, "mesh left its source lot")
        weights = ((1000-u)*(1000-v),u*(1000-v),u*v,(1000-u)*v)
        return tuple(sum(p[k]*w for p,w in zip(order,weights)) for k in (0,1))

    def local(u,v):
        return tuple(w//1000000 for w in local_num(u,v))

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
    verts, faces, solids = [], [], []
    w_guard = (18000+width-1)//width
    d_guard = (18000+depth-1)//depth
    require(0 < w_guard < 100 and 0 < d_guard < 100, "invalid wall thickness")

    def solid(u0,v0,u1,v1,y0,y1,tag):
        if u1 <= u0 or v1 <= v0 or y1 <= y0:
            return
        box = (u0,v0,y0,u1,v1,y1)
        require(not any(all(box[i] < b[3+i] and b[i] < box[3+i] for i in range(3))
                        for b,_ in solids), "overlapping proposed solids")
        solids.append((box,tag))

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

    def wall(p,q,x0,x1,y0,y1,material, collision_face=None):
        if x1>x0 and y1>y0:
            s,t = at(p,q,x0),at(p,q,x1)
            quad([xyz(s,y0),xyz(t,y0),xyz(t,y1),xyz(s,y1)],material)
            if collision_face == 0:
                solid(s[0],80,t[0],80+d_guard,y0,y1,"wall")
            elif collision_face == 2:
                solid(t[0],920-d_guard,s[0],920,y0,y1,"wall")
            elif collision_face == 1:
                solid(1000-w_guard,max(s[1],80+d_guard),1000,min(t[1],920-d_guard),y0,y1,"wall")
            elif collision_face == 3:
                solid(0,max(t[1],80+d_guard),w_guard,min(s[1],920-d_guard),y0,y1,"wall")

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
                wall(p,q,l,c1,y0,y1,"weathered-panel",face)
                wall(p,q,c2,r,y0,y1,"weathered-panel",face)
                wall(p,q,c1,c2,y0,bottom,"weathered-panel",face)
                wall(p,q,c1,c2,top,y1,"weathered-panel",face)
    top = sill+height
    quad([xyz(p,top+10) for p in inset],"flat-dark-roof")
    for p,q in zip(inset,inset[1:]+inset[:1]):
        wall(p,q,0,1000,top,top+10,"roof-fascia")
    # Collider primitives occupy disjoint rectangles in the exact site frame.
    # Preserve the entry aperture and avoid pretending there is a walkable interior.
    solid(0,80,1000,920,sill-10,sill,"base-slab")
    solid(0,80,1000,920,top,top+10,"roof-slab")
    for storey in range(1,levels):
        deck=sill+storey*280
        solid(w_guard,80+d_guard,1000-w_guard,920-d_guard,deck-10,deck,"interior-deck-no-stairs")
    for u,v in ((120,200),(820,200),(120,740),(820,740)):
        post = [local(i,j) for i,j in ((u,v),(u+60,v),(u+60,v+60),(u,v+60))]
        low, high, wet, area = support(tile,post)
        require(not wet and area>0 and high<=sill-10,"unverified pier bearing")
        solid(u,v,u+60,v+60,math.floor(low)-5,sill-10,"terrain-bearing-pier")
    if use != "housing":
        monitor = ((260,350),(740,350),(740,650),(260,650))
        for p,q in zip(monitor,monitor[1:]+monitor[:1]):
            wall(p,q,0,1000,top+10,top+115,"workshop-roof-monitor")
        solid(260,350,740,350+d_guard,top+10,top+115,"roof-monitor-wall")
        solid(260,650-d_guard,740,650,top+10,top+115,"roof-monitor-wall")
        solid(260,350+d_guard,260+w_guard,650-d_guard,top+10,top+115,"roof-monitor-wall")
        solid(740-w_guard,350+d_guard,740,650-d_guard,top+10,top+115,"roof-monitor-wall")
        solid(260,350,740,650,top+115,top+125,"roof-monitor-slab")
        quad([xyz(p,top+125) for p in monitor],"flat-dark-roof")
        for p,q in zip(monitor,monitor[1:]+monitor[:1]):
            wall(p,q,0,1000,top+115,top+125,"roof-fascia")
    # Internal preview contract; coordinates are explicitly x,z,y.
    model["decision_id"] = digest(b"STRATA/a00-dev-exterior-decision/v1", model)
    colliders = []
    for (u0,v0,y0,u1,v1,y1),tag in solids:
        xy = [local_num(u,v) for u,v in ((u0,v0),(u1,v0),(u1,v1),(u0,v1))]
        require(strictly_convex(xy), "invalid local projection")
        colliders.append({
            "kind":"extruded-quad-xzy", "role":tag,
            "corners_xz_numerator_cm":xy, "xz_denominator":1000000, "y_range_cm":[y0,y1],
        })
    return {"parcel_id": parcel, "decision": model, "positions_xzy_cm": verts,
            "triangles_with_material": faces, "draw_double_sided": True,
            "raw_development_collision_solids": colliders,
            "a07_admission": None, "a05_admission": None}


def strictly_convex(p):
    def turn(a,b,c):
        return (b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])
    signs=[turn(p[i-2],p[i-1],p[i]) for i in range(len(p))]
    return len(p)==4 and (min(signs)>0 or max(signs)<0)


def positive_overlap(a,b):
    # Convex polygons: boundary contact is allowed, overlapping area is not.
    for p in (a,b):
        for u,v in zip(p,p[1:]+p[:1]):
            dx,dz = v[0]-u[0],v[1]-u[1]
            x,y = ([dx*w[1]-dz*w[0] for w in q] for q in (a,b))
            if max(x)<=min(y) or max(y)<=min(x):
                return False
    return True


def check_world_solids(solids):
    boxes = []
    for solid in solids:
        p = solid["corners_xz_numerator_cm"]
        lo,hi = solid["y_range_cm"]
        require(solid["xz_denominator"]==1000000 and lo < hi and strictly_convex(p), "invalid solid")
        for q,a,b in boxes:
            require(not (lo < b and a < hi and positive_overlap(p,q)),
                    "overlapping world-space collider primitives")
        boxes.append((p,lo,hi))


def open_region(raw, assignment_bytes, region, district, radius):
    site_receipt = intake(raw,region,district,radius)
    indexed = {s["parcel_id"]:s for s in site_receipt["sites"]}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        prefix=f"{region[0]}_{region[1]}/"
        original=archive.read(prefix+"metro.tsv")
        tile=Tile(archive.read(prefix+"nature.bin"),original.decode().splitlines()[0].split("\t"))
    require(verify(BytesTable(original),BytesTable(assignment_bytes)) > 0,"missing observed assignments")
    assignments={r[2]:r for line in assignment_bytes.decode().splitlines()[1:] if (r:=line.split("\t"))}

    def load(parcel):
        require(parcel in indexed and parcel in assignments,"requested parcel is not admitted organic intake")
        built = generate(indexed[parcel],assignments[parcel],tile)
        check_world_solids(built["raw_development_collision_solids"])
        return built

    return load


def build(raw, assignment_bytes, region, district, radius, parcels=()):
    site_receipt = emit(raw,region,district,radius)
    if not parcels:
        selected = site_receipt["selected_for_actual_producer"]
        require(set(selected)=={"housing","service_or_workshop"}, "no real mixed dry subset")
        parcels=[selected[k]["parcel_id"] for k in sorted(selected)]
    require(len(set(parcels))==len(parcels),"duplicate parcel request")
    load=open_region(raw,assignment_bytes,region,district,radius)
    buildings=[load(p) for p in parcels]
    require(sorted(b["decision"]["purpose"] for b in buildings)==["housing","workshop"],
            "preview requires one housing and one actual workshop")
    check_world_solids([v for b in buildings for v in b["raw_development_collision_solids"]])
    out={"status":"computed_dev_exteriors_and_raw_solids","a05_admitted":False,"physics_accepted":False,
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
