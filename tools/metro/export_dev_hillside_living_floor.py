"""Living floor for the exact A05 hillside podval: above-grade producer only.

No mutation/admission of the cut or basement. Exact bearing geometry from the
original substructure, not a real-world structural engineering calculation.
"""
import argparse
import hashlib
from pathlib import Path

from export_dev_exteriors import canonical, digest
from export_dev_hillside_podval import ASSIGNMENT, PARCEL, build as basement_build
from verify_seam_approaches import require

BASEMENT_RAW="0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b"
DECK=76800
PAD=(-89700,50550,-88650,51950)
ORIGIN=(-88500,52050)
CLEAR=211
RADIUS=32
UPPER_SCHEMA="STRATA_A00_DEV_HILLSIDE_LIVING_FLOOR_V1"


def xyz(u,v):
    return (ORIGIN[0]-v,ORIGIN[1]-u)


def corners(u,v,U,V):
    return [xyz(u,v),xyz(U,v),xyz(U,V),xyz(u,V)]


def rect(s):
    require(s["xz_denominator"]==1 and len(s["corners_xz_numerator_cm"])==4,"unexpected bearing primitive")
    x,z=zip(*s["corners_xz_numerator_cm"])
    u,U=ORIGIN[1]-max(z),ORIGIN[1]-min(z)
    v,V=ORIGIN[0]-max(x),ORIGIN[0]-min(x)
    require(set(s["corners_xz_numerator_cm"])==set(corners(u,v,U,V)),"misaligned bearing rectangle")
    return (u,v,U,V,*s["y_range_cm"],s["role"])


def overlaps(a,b):
    return all(max(a[i],b[i])<min(a[j],b[j]) for i,j in ((0,2),(1,3),(4,5)))


def area_covered(target, rects):
    a,b,c,d=target
    return sum(max(0,min(c,U)-max(a,u))*max(0,min(d,V)-max(b,v)) for u,v,U,V,*_ in rects)==(c-a)*(d-b)


def geometric_route(local,route):
    for a,b in zip(route,route[1:]):
        u,v,y=a
        U,V,Y=b
        require(y==Y==DECK,"geometric upper route lost deck datum")
        sweep=(min(u,U)-RADIUS,min(v,V)-RADIUS,max(u,U)+RADIUS,max(v,V)+RADIUS,y,y+CLEAR)
        require(not any(overlaps(sweep,r) for r in local),"occupied household route blocked")


def no_cut_conflict(local,podval):
    cut=podval["terrain_cut_requirement"]
    x,z=zip(*cut["cut_mask_xz_cm"])
    require((min(x),min(z),max(x),max(z))==PAD and tuple(cut["chunk"])==(-9,5),"misaligned basement mask")
    below=[rect(s) for s in podval["raw_development_collision_solids"]]
    require(not any(overlaps(s,o) for s in local for o in below),"upper floor intersects basement structure")
    require(not any(overlaps(s,(730,290,870,845,DECK,DECK+CLEAR)) for s in local),
            "building obstructs exact open basement stairwell")
    route=[(ORIGIN[1]-z,ORIGIN[0]-x,y) for x,z,y in podval["route_xzy_cm"]]
    for (u,v,y),(U,V,Y) in zip(route,route[1:]):
        clearance=(min(u,U)-RADIUS,min(v,V)-RADIUS,max(u,U)+RADIUS,max(v,V)+RADIUS,
                   min(y,Y),max(y,Y)+CLEAR)
        require(not any(overlaps(s,clearance) for s in local),"upper blocks original basement route")
    return below


def compose(podval):
    require(hashlib.sha256(canonical(podval)).hexdigest()==BASEMENT_RAW,"unexpected exact cut/foundation package")
    require(podval["parcel_id"]==PARCEL and podval["assignment_id"]==ASSIGNMENT
            and podval["source_epoch"]==2 and podval["deck_y_cm"]==DECK
            and podval["unmet_housing_before"]>0 and podval["raw_housing_capacity_added"]==40,
            "authored housing purpose or basement geometry mismatch")
    local,verts,faces,solids=[],[],[],[]
    caps=[]
    y=DECK
    roof=y+276
    envelope=(100,150,1500,1200)

    def box(r,l,h,role,material,bears=False):
        a,b,c,d=r
        require(100<=a<c<=1500 and 150<=b<d<=1200 and y<=l<h,
                "upper geometry outside exact pad")
        cell=(*r,l,h,role)
        require(not any(overlaps(q,cell) for q in local),"overlapping upper solid: "+role)
        local.append(cell)
        footprint=corners(*r)
        idx=len(verts)
        verts.extend((*p,w) for w in (l,h) for p in footprint)
        for i,j,k,m in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            faces.extend(((idx+i,idx+j,idx+k,material),(idx+i,idx+k,idx+m,material)))
        solids.append({"kind":"extruded-quad-xzy","role":role,"corners_xz_numerator_cm":footprint,
                       "xz_denominator":1,"y_range_cm":[l,h]})
        if bears:
            require(l==y,"load transfer must start at exact inherited deck")
            caps.append((r,role))

    panel="grey-board-marked-concrete"
    internal="old-limewashed-partition"
    lintel="cast-concrete-bearing-beam"
    box((100,150,735,185),y,roof,"front-left-bearing",panel,True)
    box((865,150,1500,185),y,roof,"front-right-bearing",panel,True)
    box((735,150,865,185),y+225,roof,"site-stoop-opening-lintel",lintel)
    box((100,1165,1500,1200),y,roof,"rear-bearing",panel,True)
    for ul,ur,name in ((100,135,"north"),(1465,1500,"south")):
        for a,b in ((185,425),(565,930),(1050,1165)):
            box((ul,a,ur,b),y,roof,name+"-bearing-spandrel",panel,True)
        for a,b in ((425,565),(930,1050)):
            box((ul,a,ur,b),y,y+95,name+"-window-plinth",panel,True)
            box((ul,a,ur,b),y+215,roof,name+"-window-lintel",lintel)
            box((ul+12,a,ul+16,b),y+95,y+215,name+"-window-glazing","dusty-recessed-glass")

    # No floor in the 140cm shaft. Lower original opening remains intact
    # under a clear roof; upstairs walls separate sleeping/living from stair.
    box((730,845,870,875),y,y+105,"rear-stair-fall-guard","weathered-steel-guard")
    for a,b in ((585,620),(980,1015)):
        box((a,845,b,875),y,y+246,"transverse-bearing-post",lintel,True)
    box((135,845,1465,875),y+246,roof,"transverse-roof-beam",lintel)
    box(envelope,roof,roof+22,"flat-slab-roof","aged-bituminous-roof")

    routes=[]
    rooms=[]
    deck_tests=[]
    for flip in (False,True):
        unit="south" if flip else "north"
        def ur(a,A): return (1600-A,1600-a) if flip else (a,A)
        def prism(a,b,c,d,l,h,role,mat=internal):
            aa,cc=ur(a,c)
            box((aa,b,cc,d),y+l,y+h,unit+"-"+role,mat)
        def point(u,v): return (1600-u if flip else u,v,y)
        # Divider's foyer portal sits fully on original upper-entry landing;
        # adjacent stair's 130cm lane is never interrupted by these walls.
        prism(695,185,730,290,225,270,"foyer-side-door-lintel")
        prism(695,280,730,845,0,225,"stair-side-partition")
        prism(695,290,730,845,225,276,"stair-side-ceiling-closure")
        prism(695,845,730,875,0,246,"stair-guard-side-closure")
        prism(695,875,730,1165,0,276,"rear-privacy-wall")
        # Full south/north unit separation continues in the rear; a common
        # dead-end service niche is accessible from neither private room.
        prism(135,640,435,660,0,270,"bedroom-partition-a")
        prism(560,640,695,660,0,270,"bedroom-partition-b")
        prism(435,640,560,660,225,270,"bedroom-door-lintel")
        prism(135,850,350,870,0,246,"wet-room-crosswall")
        prism(330,870,350,875,0,246,"wet-room-jamb-beam")
        prism(330,875,350,885,0,270,"wet-room-jamb-a")
        prism(330,1015,350,1165,0,270,"wet-room-jamb-b")
        prism(330,885,350,1015,225,270,"wet-room-lintel")
        prism(145,430,205,595,0,92,"kitchen-counter","faded-kitchen-enamel")
        prism(270,320,390,410,0,80,"living-bench","aged-painted-timber")
        prism(489,1030,684,1130,0,67,"sleeping-bed","worn-linen-over-timber")
        prism(150,1090,216,1150,0,79,"sanitary-fixture","worn-white-enamel")
        common=[(800,225),(620,225)]
        routes.extend([
            [point(*p) for p in common+[(500,225),(500,485),(250,485)]],
            [point(*p) for p in common+[(500,225),(500,755),(500,960)]],
            [point(*p) for p in common+[(500,225),(500,755),(500,950),(250,950)]],
        ])
        for label,a,b,c,d in (
            ("living-and-kitchen",135,185,695,640),
            ("sleeping-room",350,660,695,1165),
            ("sanitary-room",135,870,330,1165),
        ):
            lo,hi=ur(a,c)
            rooms.append({"unit":unit,"purpose":label,"local_u_v_cm":[lo,b,hi,d],
                          "gross_simple_room_rect_cm2":(hi-lo)*(d-b)})
            deck_tests.append((lo,b,hi,d))
    # Back of well needs a guard; remove any head-height barrier across the actual entrance.
    below=no_cut_conflict(local,podval)
    deck=[r for r in below if r[5]==y and r[6].startswith("upper-")]
    bearing=[r for r in below if r[5]==y-22 and r[6] in {
        "front-foundation","rear-foundation","left-retaining-wall","right-retaining-wall",
        "storage-bearing-left","storage-bearing-right"}]
    load_paths=[]
    for r,role in caps:
        require(area_covered(r,deck) and area_covered(r,bearing),"upper load does not reach inherited bearing: "+role)
        hit=[o[6] for o in bearing if max(r[0],o[0])<min(r[2],o[2]) and max(r[1],o[1])<min(r[3],o[3])]
        load_paths.append({"upper_role":role,"local_load_rect_cm":r,"basement_bearing_roles":hit})
    for r in deck_tests:
        require(area_covered(r,deck),"habitable room leaves structural deck")
    for u,v,U,V,l,_,role in local:
        if l==y:
            require(area_covered((u,v,U,V),deck),"unbacked deck contact: "+role)
    routes.insert(0,[(800,150,y),(800,225,y)])
    for route in routes:
        geometric_route(local,route)
        # At the open structural front the first 32cm overlaps a real stoop,
        # below the same top landing; all remaining witnesses stay over deck.
        for (u,v,_),(U,V,_) in zip(route,route[1:]):
            rr=(min(u,U)-RADIUS,max(150,min(v,V)-RADIUS),max(u,U)+RADIUS,max(v,V)+RADIUS)
            require(area_covered(rr,deck),"occupied path leaves inherited supported deck")
    return {"schema":UPPER_SCHEMA,"parcel_id":PARCEL,"assignment_id":ASSIGNMENT,"source_epoch":2,
            "source_street_id":podval["source_street_id"],"source_nature_sha256":podval["source_nature_sha256"],
            "basement_raw_sha256":BASEMENT_RAW,"basement_content_sha256":podval["content_sha256"],
            "building_local_u_v_anchor_xz_cm":ORIGIN,"inherited_cut_unchanged":True,
            "program":"two modeled first-floor dwellings; original +40 raw housing capacity is inspiration, not delivered occupants",
            "authored_housing_capacity_raw":podval["raw_housing_capacity_added"],
            "above_grade_storeys":1,"exact_deck_y_cm":y,"above_grade_roof_y_cm":roof+22,
            "source_rooms":rooms,"bearing_geometry_witness":load_paths,
            "upper_load_structure":"roof slab meets perimeter and raised transverse beam; beam meets two exact deck-supported posts",
            "inherited_stair_well_local_rect_cm":[730,290,870,845],
            "geometric_household_routes_xzy_cm":[[(*xyz(u,v),k) for u,v,k in waypoints] for waypoints in routes],
            "preserved_lower_route_points":len(podval["route_xzy_cm"]),
            "positions_xzy_cm":verts,"triangles_with_material":faces,"raw_development_collision_solids":solids,
            "draw_double_sided":True,
            "physics_accepted":False,"a05_canonical_accepted":False,
            "scope":"modeled inhabited layout only; no confirmed occupants, structural strength, utilities, or player route"}


def build(raw,assignments,carrier):
    seeded=compose(basement_build(raw,assignments,carrier))
    seeded["content_sha256"]=digest(b"STRATA/a00-hillside-living-floor/dev1",seeded)
    return seeded


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("archive","assignments","natural_carrier"):
        p.add_argument(a,type=Path)
    o=p.parse_args()
    print(canonical(build(o.archive.read_bytes(),o.assignments.read_bytes(),o.natural_carrier.read_bytes())).decode())
