"""Produce a local, causal, callable development block without changing pilot ABI.

Housing and workshop reuse the exact verified original grammar. The public
program adds two individually supported terraced volumes where its native
assignment and continuous natural grade permit. None implies game admission.
"""
import argparse
import hashlib
import io
import math
import zipfile
from collections import Counter
from fractions import Fraction
from pathlib import Path

from audit_lot_assignments import verify
from export_dev_exteriors import (
    BytesTable, canonical, check_world_solids, digest, length,
    open_region, positive_overlap, road_access,
)
from export_dev_local_alignment import build_local
from export_natural_support import area2, support
from export_neighborhood_intake import intake
from verify_seam_approaches import require
from verify_seam_profile import Tile

CLUSTER_REGION = (-1, 0)
DISTRICT = 1
TERRAIN_CARRIER_COVERAGE_CM = (-110000, 40000, -70000, 60000)


def distance_to_segment(p,a,b):
    vx,vz=b[0]-a[0],b[1]-a[1]
    require(vx or vz,"zero route segment")
    t=max(0,min(1,Fraction((p[0]-a[0])*vx+(p[1]-a[1])*vz,vx*vx+vz*vz)))
    return (p[0]-a[0]-t*vx)**2+(p[1]-a[1]-t*vz)**2


def model_public(site, receipt, tile):
    _,event,parcel,street,_,_,era,purpose,_,need,before,added,_,_,_,street_width=receipt
    require(purpose=="public" and site["parcel_id"]==parcel and site["street_id"]==street
            and site["parcel_birth_epoch"]==int(era) and int(before)<int(need)
            and site["organic_capacity_raw"]==int(added),"wrong public source and unmet need")
    require(int(street_width)>=500,"public frontage too narrow for model")
    corners=site["ordered_corners_xz_cm"]
    du,dv=length(corners[0],corners[1]),length(corners[0],corners[3])
    require(min(du,dv)>=1400,"public site too small for 2.4m clear front portal")
    den=1000000

    def point(u,v):
        require(0<=u<=1000 and 0<=v<=1000,"public volume leaves own lot")
        weights=((1000-u)*(1000-v),u*(1000-v),u*v,(1000-u)*v)
        return tuple(sum(p[k]*w for p,w in zip(corners,weights)) for k in (0,1))

    def position(u,v,y):
        x,z=point(u,v)
        return (x//den,z//den,y)

    def xy(rect):
        u,v,w,t=rect
        return [point(*p) for p in ((u,v),(w,v),(w,t),(u,t))]

    meshes,triangles,solids,terraces=[],[],[],[]
    guard_u=(18000+du-1)//du
    guard_v=(18000+dv-1)//dv

    def prism(rect,y0,y1,role,material):
        u,v,w,t=rect
        if not (u<w and v<t and y0<y1):return
        corners_rec=xy(rect)
        solids.append({"kind":"extruded-quad-xzy","role":role,
                       "corners_xz_numerator_cm":corners_rec,
                       "xz_denominator":den,"y_range_cm":[y0,y1]})
        uv=((u,v),(w,v),(w,t),(u,t))
        base=len(meshes)
        meshes.extend(position(x,z,y) for y in (y0,y1) for x,z in uv)
        for a,b,c,d in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            triangles.extend(((base+a,base+b,base+c,material),(base+a,base+c,base+d,material)))

    # Site frontage and true slope split the 60-unit public brief into a
    # low forecourt pavilion and a narrower uphill hall. No look-up by era
    # and no invented construction lineage: heights are explicit dev rules.
    main=(100,0,900,470)
    annex=(160,510,840,960)
    nominal_area_cm2 = du*dv*(800*470+680*450)//1000000
    require(nominal_area_cm2>=1200000 and int(added)*18000<=nominal_area_cm2,
            "source public demand cannot fit the two dry floor plates")
    for number,rect in enumerate((main,annex)):
        a,b,c,d=rect
        poly=[(x//den,z//den) for x,z in xy(rect)]
        low,high,wet,area=support(tile,poly)
        require(not wet and area>0 and high-low<=120,"public terrace lacks true dry support")
        sill=math.ceil(high)+10
        height=390+min(130,int(added)*2) if number==0 else 325
        top=sill+height
        opening=max(100,(240000+du-1)//du)
        mid=(a+c)//2
        require(mid-opening//2>a+guard_u and mid+opening//2<c-guard_u,
                "modeled public opening does not fit façade")
        prism(rect,sill-10,sill,"public-base","poured-concrete")
        prism(rect,top,top+14,"public-roof","aged-dark-roof")
        entrance_left,entrance_right=mid-opening//2,mid+opening//2
        prism((a,b,entrance_left,b+guard_v),sill,top,"public-front-pier","pale-weathered-concrete")
        prism((entrance_right,b,c,b+guard_v),sill,top,"public-front-pier","pale-weathered-concrete")
        prism((entrance_left,b,entrance_right,b+guard_v),sill+260,top,"public-entry-lintel","pale-weathered-concrete")
        prism((a,d-guard_v,c,d),sill,top,"public-rear","stained-concrete")
        prism((a,b+guard_v,a+guard_u,d-guard_v),sill,top,"public-side","stained-concrete")
        prism((c-guard_u,b+guard_v,c,d-guard_v),sill,top,"public-side","stained-concrete")
        # Independent piers, positioned under the respective slab and
        # terminated at the exact local bearing surface below it.
        for u,v in ((a+50,b+42),(c-100,b+42),(a+50,d-86),(c-100,d-86)):
            post=(u,v,u+50,v+44)
            support_low,support_high,wet,post_area=support(tile,[(x//den,z//den) for x,z in xy(post)])
            require(not wet and post_area>0 and support_high<=sill-10,"unverified bearing pier")
            prism(post,math.floor(support_low)-5,sill-10,"terrain-bearing-pier","poured-concrete")
        terraces.append({"footprint_xz_cm":poly,"sill_cm":sill,"top_cm":top+14,
                         "exact_natural_height_extrema_cm":[str(low),str(high)],
                         "passage_to_other_terrace_accepted":False})
    require(abs(terraces[0]["sill_cm"]-terraces[1]["sill_cm"])>=15,
            "public terrace step not justified by site grade")
    access=road_access(tile,site["road_attachment_xz_cm"],site["entrance_xz_cm"],terraces[0]["sill_cm"])
    check_world_solids(solids)
    model={"assignment_id":event,"parcel_id":parcel,"street_id":street,
           "grammar":"two-terrace-public-pavilion","purpose":"public","levels":1,
           "raw_capacity_target":int(need),"raw_capacity_before":int(before),"raw_capacity_added":int(added),
           "source_epoch":int(era),"source_nature_sha256":tile.sha,
           "scope":"explicit development construction model; no historical state or completed public access",
           "source_terraces":terraces,"access":access}
    model["decision_id"]=digest(b"STRATA/a00-dev-public-terrace/v1",model)
    return {"parcel_id":parcel,"decision":model,"positions_xzy_cm":meshes,
            "triangles_with_material":triangles,"draw_double_sided":True,
            "raw_development_collision_solids":solids,"a05_admission":None,"a07_admission":None}


def open_cluster(raw,assignment_bytes,radius_cm=11000):
    require(1<=radius_cm<=18000,"invalid local cluster radius")
    district=intake(raw,CLUSTER_REGION,DISTRICT,18000)
    corridor=build_local(raw)
    path=corridor["centerline_xz_cm"]
    bounds=TERRAIN_CARRIER_COVERAGE_CM
    sites={}
    for site in district["sites"]:
        if not all(bounds[0]<=x<=bounds[2] and bounds[1]<=z<=bounds[3]
                   for x,z in site["ordered_corners_xz_cm"]):
            continue
        endpoint=site["road_attachment_xz_cm"]
        if min(distance_to_segment(endpoint,a,b) for a,b in zip(path,path[1:]))<=radius_cm**2:
            sites[site["parcel_id"]]=site
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        table=archive.read("-1_0/metro.tsv")
        tile=Tile(archive.read("-1_0/nature.bin"),table.decode().splitlines()[0].split("\t"))
    require(verify(BytesTable(table),BytesTable(assignment_bytes))>0,"missing native lot assignments")
    assigned={r[2]:r for line in assignment_bytes.decode().splitlines()[1:] if (r:=line.split("\t"))}
    shared=open_region(raw,assignment_bytes,CLUSTER_REGION,DISTRICT,18000)

    def load(parcel):
        require(parcel in sites and parcel in assigned,"parcel is not indexed in this corridor block")
        if sites[parcel]["organic_purpose"]=="public":
            return model_public(sites[parcel],assigned[parcel],tile)
        return shared(parcel)

    metadata={"schema":"STRATA_A00_DEV_CAUSAL_BLOCK_V1","region":CLUSTER_REGION,"district":DISTRICT,
              "planning_context":district["planning_context"],"source_tile_sha256":tile.sha,
              "input_zip_sha256":district["archive_sha256"],
              "assignment_sha256":hashlib.sha256(assignment_bytes).hexdigest(),
              "corridor_sha256":hashlib.sha256(canonical(corridor)).hexdigest(),
              "corridor_radius_cm":radius_cm,"existing_terrain_coverage_cm":bounds,
              "indexed_lots":list(sites),"a05_admitted":False,"physics_accepted":False}
    return metadata,load,sites


def ensure_inside_source(poly, solids):
    for record in solids:
        denom=record["xz_denominator"]
        require(denom>0,"invalid source comparison denominator")
        for x,z in record["corners_xz_numerator_cm"]:
            signs=[]
            for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1]):
                signs.append((c-a)*(z-denom*b)-(d-b)*(x-denom*a))
            require(min(signs)>=0 or max(signs)<=0,"development solid leaves source lot")


def build_cluster(raw,assignment_bytes,radius_cm=11000):
    metadata,load,sites=open_cluster(raw,assignment_bytes,radius_cm)
    result=[]
    rejects={}
    for p in metadata["indexed_lots"]:
        try:
            built=load(p)
            ensure_inside_source(sites[p]["ordered_corners_xz_cm"],built["raw_development_collision_solids"])
            result.append(built)
        except ValueError as e:
            rejects[p]=str(e)
    # Lot polygons are separated on the ground, so if every solid is
    # confined to its own polygon this proves no cross-parcel overlap.
    occupied=[sites[b["parcel_id"]]["ordered_corners_xz_cm"] for b in result]
    require(not any(positive_overlap(a,b) for i,a in enumerate(occupied) for b in occupied[:i]),
            "development buildings occupy overlapping horizontal lot interiors")
    xp=[p[0] for poly in occupied for p in poly]
    zp=[p[1] for poly in occupied for p in poly]
    roof_elevations=[max(p[2] for p in b["positions_xzy_cm"]) for b in result]
    stats={"purpose":dict(Counter(b["decision"]["purpose"] for b in result)),
           "rotated_lots":sum(all(sites[b["parcel_id"]]["street_heading_xz"]) for b in result),
           "source_lot_area_cm2_exact":str(Fraction(sum(area2(p) for p in occupied),2)),
           "occupied_lot_bounding_rect_cm2":(max(xp)-min(xp))*(max(zp)-min(zp)) if xp else 0,
           "roof_elevation_range_cm":[min(roof_elevations),max(roof_elevations)] if roof_elevations else [],
           "levels":dict(Counter(b["decision"]["levels"] for b in result)),
           "triangles":sum(len(b["triangles_with_material"]) for b in result),
           "raw_solids":sum(len(b["raw_development_collision_solids"]) for b in result)}
    payload={**metadata,"built_count":len(result),"rejected":rejects,"stats":stats,"buildings":result,
             "deliberately_connected_overbuilds":0,
             "scope":"development model only; real support checked; no occupied interiors, bridges, physics or browser admission"}
    payload["content_sha256"]=digest(b"STRATA/a00-dev-causal-block/v1",payload)
    return payload


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("--radius-cm",type=int,default=11000)
    args=p.parse_args()
    print(canonical(build_cluster(args.archive.read_bytes(),args.assignments.read_bytes(),args.radius_cm)).decode())
