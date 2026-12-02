"""Draft real outside civic access on the exact #47 public parcel.

Follows unmodified natural terrain, opens two side doors in the revised
model, never changes pinned AGC2. Geometry and raw solids only, not A07.
"""
import argparse
import hashlib
import io
import math
import zipfile
from fractions import Fraction
from pathlib import Path

from export_dev_causal_block import open_cluster, ensure_inside_source
from export_dev_exteriors import canonical, check_world_solids, digest, length, positive_overlap
from export_natural_support import support
from verify_seam_approaches import require
from verify_seam_profile import Tile, coords

PARCEL="4222fff6559427a60d6bcbad726c880cb27f2edbae7ef89abcd055ca4210a096"
DEN=1000000
MAX_RISE=15
MIN_TREAD=28
BODY_WIDTH=120
HEADROOM=210


def two_vector_cross(ax,az,bx,bz):
    return ax*bz-az*bx


def verify_headroom(paths,solids):
    for poly,y,role in paths:
        for record in solids:
            bottom,top=record["y_range_cm"]
            require(not (bottom<y+HEADROOM and y<top and positive_overlap(poly,record["corners_xz_numerator_cm"])),
                    "modeled free headroom/door path obstructed: "+role)


def build_civic(raw, ar):
    meta,load,sites=open_cluster(raw,ar)
    original=load(PARCEL)
    site=sites[PARCEL]
    fr=site["ordered_corners_xz_cm"]
    du,dv=length(fr[0],fr[1]),length(fr[0],fr[3])
    guard_u=(18000+du-1)//du
    guard_v=(18000+dv-1)//dv
    terr=original["decision"]["source_terraces"]
    lower,upper=(t["sill_cm"] for t in terr)
    require(upper-lower==57 and int(original["decision"]["raw_capacity_added"])==60,
            "changed original civic need/elevation recipe")
    ytop=[t["top_cm"]-14 for t in terr]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        prefix="-1_0/"
        table=z.read(prefix+"metro.tsv").decode().splitlines()
        tile=Tile(z.read(prefix+"nature.bin"),table[0].split("\t"))
    rows=[line.split("\t") for line in table[1:]]
    street=next(r for r in rows if r[0]=="S" and r[2]==site["street_id"])
    declared_lots=[[(x*DEN,z*DEN) for x,z in map(coords,r[7].split(";"))]
                   for r in rows if r[0]=="L"]
    all_solid=[]
    verts=[]
    tris=[]
    aprons=[]
    primitive_paths=[]
    route_path=[]
    road_path=[]

    def uv(u,v):
        require(0<=u<=1000 and 0<=v<=1000,"side structure leaves site")
        weights=((1000-u)*(1000-v),u*(1000-v),u*v,(1000-u)*v)
        return tuple(sum(p[k]*w for p,w in zip(fr,weights)) for k in (0,1))

    def quad(fn,rect):
        a,b,c,d=rect
        require(a<c and b<d,"empty access polygon")
        return [fn(u,v) for u,v in ((a,b),(c,b),(c,d),(a,d))]

    def prism(poly,y0,y1,role,material="weathered-access-concrete"):
        require(y0<y1,"invalid access wedge height")
        all_solid.append({"kind":"extruded-quad-xzy","role":role,
                          "corners_xz_numerator_cm":poly,"xz_denominator":DEN,"y_range_cm":[y0,y1]})
        off=len(verts)
        verts.extend((x//DEN,z//DEN,y) for y in (y0,y1) for x,z in poly)
        for a,b,c,d in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            tris.extend(((off+a,off+b,off+c,material),(off+a,off+c,off+d,material)))

    # Rebuild exact original solids and remove only the two left wall panels.
    old_rects=((100,guard_v,100+guard_u,470-guard_v),
               (160,510+guard_v,160+guard_u,960-guard_v))
    old=[quad(uv,r) for r in old_rects]
    removed=[]
    for s in original["raw_development_collision_solids"]:
        if s["role"]=="public-side" and s["corners_xz_numerator_cm"] in old:
            removed.append(s)
            continue
        pigment={
            "public-base":"poured-concrete","public-roof":"aged-dark-roof",
            "public-front-pier":"pale-weathered-concrete","public-entry-lintel":"pale-weathered-concrete",
            "public-rear":"stained-concrete","public-side":"stained-concrete",
            "terrain-bearing-pier":"poured-concrete",
        }[s["role"]]
        prism(s["corners_xz_numerator_cm"],*s["y_range_cm"],s["role"],pigment)
    require(len(removed)==2,"could not identify exactly two source side walls")
    # New supported side-door portals align with the external landings.
    portals=[]
    for i,(rect,v0,v1,y) in enumerate(zip(old_rects,(180,620),(320,760),(lower,upper))):
        x,z,w,t=rect
        for slab in ((x,z,w,v0),(x,v1,w,t)):
            prism(quad(uv,slab),y,ytop[i],"revised-public-side-jamb")
        prism(quad(uv,(x,v0,w,v1)),y+260,ytop[i],"revised-public-side-lintel")
        portals.append({"floor_cm":y,"clear_width_cm":dv*(v1-v0)//1000,"clear_headroom_cm":260,
                        "source_facade":"left","opening_v":[v0,v1]})

    def condition(poly):
        fixed=[(Fraction(x,DEN),Fraction(z,DEN)) for x,z in poly]
        lo,hi,wet,area=support(tile,fixed)
        require(not wet and area>0,"dry exact foundation proof missing")
        return lo,hi

    def standing_clearance(poly,height,role):
        primitive_paths.append((poly,height,role))

    def landing(rect,y,role):
        card=quad(uv,rect)
        lo,hi=condition(card)
        require(hi<=y-10,"landing surface intersects natural terrain")
        prism(card,y-10,y,role)
        a,b,c,d=rect
        # Independently located bearing piers with exact per-pier terrain.
        for x,z in ((a+5,b+8),(c-20,d-22)):
            foot=quad(uv,(x,z,x+14,z+14))
            p,q=condition(foot)
            require(q<=y-10,"landing pier does not meet slab from below")
            prism(foot, math.floor(p)-4,y-10,"access-bearing-pier")
        return card

    landing((5,180,100,320),lower,"lower-side-landing")
    landing((5,392,95,620),upper,"upper-side-gallery")
    landing((5,620,160,760),upper,"upper-side-landing")
    risers=[]
    y=lower
    for u,v,role in ((500,0,"lower-front-door"),(500,250,"lower-hall"),(50,250,"lower-side-landing")):
        x,z=uv(u,v)
        route_path.append([x,z,lower,role])
    for i,rise in enumerate((15,14,14,14)):
        a,b=320+i*18,338+i*18
        y+=rise
        require(dv*(b-a)//1000>=MIN_TREAD and rise<=MAX_RISE,"side staircase dimension mismatch")
        section=quad(uv,(5,a,95,b))
        lo,hi=condition(section)
        require(hi<y,"side step would penetrate natural terrain")
        prism(section,math.floor(lo)-4,y,"grounded-side-tread")
        core=quad(uv,(12,a,88,b))
        standing_clearance(core,y,"side-tread")
        x,z=uv(50,(a+b)//2)
        route_path.append([x,z,y,"side-tread"])
        risers.append(rise)
    require(y==upper and du*76//1000>=BODY_WIDTH,"side staircase not accessible to model body")
    for u,v,role in ((50,450,"upper-side-gallery"),(50,690,"upper-side-landing"),(250,690,"upper-hall")):
        x,z=uv(u,v)
        route_path.append([x,z,upper,role])
    # Through the cut apertures, and every landing/gallery, leave explicit
    # positive-area, solid-free corridors of modeled minimum dimensions.
    for rect,y,role in (
        ((12,215,156,285),lower,"lower-door-to-landing"),
        ((125,215,555,285),lower,"lower-hall-side-circulation"),
        ((445,110,555,280),lower,"lower-front-circulation"),
        ((12,250,88,320),lower,"stair-approach-lower"),
        ((12,392,88,620),upper,"stair-exit-gallery"),
        ((12,655,300,725),upper,"upper-landing-to-door"),
    ):
        standing_clearance(quad(uv,rect),y,role)
    for x,z,a,b,h in ((5,180,9,320,lower),(5,392,9,620,upper),(5,620,9,760,upper)):
        prism(quad(uv,(x,z,a,b)),h,h+100,"outside-safety-parapet","weathered-access-concrete")
    for record in all_solid:
        ensure_inside_source(fr,[record])

    road,entry=site["road_attachment_xz_cm"],site["entrance_xz_cm"]
    entry_center=uv(500,0)
    require(all(abs(p*DEN-q)<=DEN for p,q in zip(entry,entry_center)),
            "literal authored entrance is not the quantized facade midpoint")
    step_dir=tuple(end-begin*DEN for begin,end in zip(road,entry_center))
    step_length=math.isqrt(sum(d*d for d in step_dir))//DEN
    uaxis=(fr[1][0]-fr[0][0],fr[1][1]-fr[0][1])
    require(sum(a*b for a,b in zip(step_dir,uaxis))==0,"authored apron direction is not perpendicular")
    def apron_point(t,k):
        return tuple(a*DEN+d*t//1000+u*k*1000 for a,d,u in zip(road,step_dir,uaxis))

    # Start on real 8m street's outer boundary plus clearance. There are no
    # foundations, rails or raised treads across the through-road centerline.
    a,b=map(coords,street[5].split(";"))
    dx,dz=b[0]-a[0],b[1]-a[1]
    s0=((int(street[4])//2 + 5)*1000+step_length-1)//step_length
    require(s0<1000 and s0>=0,"street width consumes source approach")
    for k in (-40,40):
        ax,az=apron_point(s0,k)
        lateral=abs(two_vector_cross(dx,dz,ax-a[0]*DEN,az-a[1]*DEN))
        require(4*lateral*lateral>=(int(street[4])*DEN)**2*(dx*dx+dz*dz),
                "entry tread starts inside road through-space")
    toe=apron_point(s0,0)
    toe_y,wet=tile.ground(*(Fraction(v,DEN) for v in toe))
    require(not wet and 0<lower-toe_y,"missing actual dry lower entrance approach")
    count=(lower-toe_y+MAX_RISE-1)//MAX_RISE
    last=toe_y
    road_path.append([*toe,toe_y,"actual-street-edge"])
    floor0=tile.ground(*(Fraction(v,DEN) for v in apron_point(s0,-40)))[0]
    floor1=tile.ground(*(Fraction(v,DEN) for v in apron_point(s0,40)))[0]
    for i in range(count):
        x=s0+(1000-s0)*i//count
        w=s0+(1000-s0)*(i+1)//count
        body=quad(apron_point,(x,-40,w,40))
        rise=toe_y+(lower-toe_y)*(i+1)//count
        require(0<rise-last<=MAX_RISE and step_length*(w-x)//1000>=MIN_TREAD,
                "modeled road-to-entry stair is too steep")
        if i==0: require(rise-min(floor0,floor1)<=MAX_RISE,"dry toe is too high across the width")
        lo,hi=condition(body)
        require(hi<rise and not any(positive_overlap(body,p) for p in declared_lots),
                "apron has missing support or overlaps a historic parcel")
        prism(body,math.floor(lo)-4,rise,"grounded-frontage-tread")
        standing_clearance(body,rise,"street-to-public-entry-tread")
        aprons.append({"top_cm":rise,"rise_cm":rise-last,"min_run_cm":step_length*(w-x)//1000})
        rpx,rpz=apron_point((x+w)//2,0)
        road_path.append([rpx,rpz,rise,"frontage-tread"])
        last=rise
    require(last==lower,"frontage does not land at exact lower sill")
    standing_clearance(quad(uv,(445,0,555,120)),lower,"lower-front-door")
    check_world_solids(all_solid)
    verify_headroom(primitive_paths,all_solid)

    block={"schema":"STRATA_A00_DEV_CIVIC_ACCESS_DRAFT_V1","parcel_id":PARCEL,
           "original_raw_parcel_sha256":hashlib.sha256(canonical(original)).hexdigest(),
           "planning_context":meta["planning_context"],"source_tile_sha256":tile.sha,
           "native_assignment_sha256":meta["assignment_sha256"],
           "before_footprints_preserved":True,"no_terrain_flattening":True,
           "development_model_only":True,"a07_walk_test_accepted":False,"a05_admitted":False,
           "validation":{"outside_door_portals":portals,"side_risers_cm":risers,
                         "min_modeled_side_tread_cm":dv*18//1000,
                         "min_modeled_side_clearance_cm":du*76//1000,"min_modeled_headroom_cm":HEADROOM,
                         "frontage_steps":aprons,"frontage_width_cm":du*80//1000,
                         "road_toe_xz_numerator_cm":toe,"xz_denominator":DEN,"terrain_edge_y_cm":toe_y,
                         "survey_entrance_xz_cm":entry,"exact_facade_center_xz_numerator_cm":entry_center,
                         "verified_free_path_rectangles":len(primitive_paths),
                         "clearance_rectangles":[{"xz_numerator_cm":p,"floor_cm":y,"role":r} for p,y,r in primitive_paths],
                         "proposed_walk_waypoints_xz_numerator_y_cm":road_path+route_path,
                         "not_a_wheelchair_ramp_or_certified_building_design":True},
           "positions_xzy_cm":verts,"triangles_with_material":tris,"raw_development_collision_solids":all_solid}
    block["content_sha256"]=digest(b"STRATA/a00-dev-civic-access-draft/v1",block)
    return block


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    args=p.parse_args()
    print(canonical(build_civic(args.archive.read_bytes(),args.assignments.read_bytes())).decode())
