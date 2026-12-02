"""Source-bound STRATA hillside podval successor candidate; never modifies natural samples."""
import argparse
import base64
import hashlib
import io
import json
import math
import struct
import zipfile
from pathlib import Path
from fractions import Fraction

from audit_lot_assignments import verify
from export_dev_exteriors import BytesTable, canonical, digest
from export_natural_support import area2, clip, support
from export_neighborhood_intake import intake
from verify_seam_approaches import require
from verify_seam_profile import Tile

SOURCE="1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
ASSIGNMENTS="941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"
CARRIER="67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c"
PARCEL="dd6356429b38b57db5fbaf5bd021a20066ab4e176dfba966193bfaece46a0623"
ASSIGNMENT="a157365bd20d703aecea7521c46d079d386b783d9224aa904bf09892e2b84987"
DRY_MARGIN=250

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def surface_clear(water, bounds):
    x,z,X,Z=bounds
    boundary=((x-DRY_MARGIN,z-DRY_MARGIN),(X+DRY_MARGIN,z-DRY_MARGIN),
              (X+DRY_MARGIN,Z+DRY_MARGIN),(x-DRY_MARGIN,Z+DRY_MARGIN))
    vs=[(Fraction(int(a),n),Fraction(int(b),n)) for a,b,n,_ in water['vertices_rational_cm']]
    for a,b,c,_ in water['triangles']:
        p=[vs[a],vs[b],vs[c]]
        for left,right in zip(boundary,boundary[1:]+boundary[:1]):
            if not p: break
            p=clip(p,left,right)
        require(not p,"standing-water surface intersects protected excavation setback")
    for a,_,b,c,_,d,*extra in water['channel_edges']:
        # The producer's centerline corridor is only an exclusion bound, not a drain.
        require(max(a,c)<x-DRY_MARGIN or min(a,c)>X+DRY_MARGIN or
                max(b,d)<z-DRY_MARGIN or min(b,d)>Z+DRY_MARGIN,
                "modeled channel intersects protected excavation setback")

def model(site, row, tile, water, carrier):
    parcel=site['parcel_id']
    require(row[1]==ASSIGNMENT and row[2:4]==[parcel,site['street_id']] and
            row[5:8]==['1','2','housing'] and int(row[10])<int(row[9]) and
            int(row[11])==site['organic_capacity_raw'] and int(row[11])>0,
            "assignment is not positive native housing demand")
    a,b,c,d=site['ordered_corners_xz_cm']
    require((b,c,d)==((a[0],a[1]-1600),(a[0]-1300,a[1]-1600),(a[0]-1300,a[1])),
            "source alignment outside exact downhill axis grammar")
    def p(u,v): return (a[0]-v,a[1]-u)
    def rect(u,v,U,V): return [p(u,v),p(U,v),p(U,V),p(u,V)]
    pad=(100,150,1500,1200)
    poly=rect(*pad)
    lo,hi,wet,projected=support(tile,poly)
    require(not wet and not site['natural_wetness_detected_at_sample'] and
            projected==2*1400*1050 and 120<=hi-lo<=200,"wet/unsupported hillside foundation")
    x,X=sorted((poly[0][0],poly[2][0]))
    z,Z=sorted((poly[0][1],poly[2][1]))
    surface_clear(water,(x,z,X,Z))
    grade=math.ceil(hi)+50
    front_low,front_hi,front_wet,_=support(tile,rect(735,0,865,150))
    require(not front_wet and 40<=grade-front_hi<=76 and front_hi-front_low<=25,
            "natural approach cannot receive the bounded stoop")
    # Adjacent route is observed natural source, not a claim about a built sidewalk.
    road=site['road_attachment_xz_cm']
    entry=site['entrance_xz_cm']
    access_poly=[(road[0],road[1]-50),(road[0],road[1]+50),p(750,0),p(850,0)]
    access_lo,access_hi,access_wet,_=support(tile,access_poly)
    require(entry==p(800,0) and road==(a[0]+1000,a[1]-800) and
            not access_wet and access_hi-access_lo<=120 and
            0<=grade-51-tile.ground(*p(800,18))[0]<=17,
            "source street/parcel approach not downhill and gentle")
    # Preserve the C1 natural record and require the complete selected cut in one chunk.
    chunk=(x//10000,z//10000)
    require((X//10000,Z//10000)==chunk,"partial or split carrier cut")
    selected=[r for r in carrier['chunks'] if tuple(r['chunk'])==chunk]
    require(len(selected)==1,"missing inherited natural carrier")
    natural=selected[0]
    inherited=base64.b64decode(natural['record_b64'],validate=True)
    require(sha(inherited)==natural['raw_sha256'] and
            len(inherited)==1057 and struct.unpack_from('<qq',inherited,34)==chunk,
            "invalid inherited record bytes")
    floor=grade-260
    subgrade=floor-30
    cut_depth=hi-subgrade
    require(210<=grade-22-floor<=250 and 85<lo-subgrade<=cut_depth<=300,
            "vertical support/clearance envelope exceeded")
    positions,triangles,solids,local=[],[],[],[]
    def box(u,v,U,V,y,Y,role,material='poured-concrete'):
        require(0<=u<U<=1600 and 0<=v<V<=1300 and y<Y,"invalid structure extent")
        cell=(u,v,U,V,y,Y)
        require(all(max(u,j[0])>=min(U,j[2]) or max(v,j[1])>=min(V,j[3]) or
                    max(y,j[4])>=min(Y,j[5]) for j in local),"overlapping structural solids")
        footprint=rect(u,v,U,V)
        n=len(positions)
        positions.extend([(*q,height) for height in (y,Y) for q in footprint])
        for i,j,k,l in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            triangles.extend(((n+i,n+j,n+k,material),(n+i,n+k,n+l,material)))
        local.append((*cell,role))
        solids.append(dict(kind='extruded-quad-xzy',role=role,
                           corners_xz_numerator_cm=footprint,xz_denominator=1,y_range_cm=[y,Y]))
    def route_point(u,v,Y):
        require(all(not (q[0]-32<u<q[2]+32 and q[1]-32<v<q[3]+32 and
                         max(Y,q[4])<min(Y+211,q[5]) and not is_step(q[-1],q[5]-Y))
                    for q in local),"route standing-clearance failure")
        require(any(q[0]<=u<=q[2] and q[1]<=v<=q[3] and q[5]==Y for q in local),
                "route waypoint without support")
        return [*p(u,v),Y]

    box(*pad,subgrade,floor,'foundation-bearing-raft')
    box(100,150,1500,185,floor,grade-22,'front-foundation')
    box(100,1165,1500,1200,floor,grade-22,'rear-foundation')
    box(100,185,135,1165,floor,grade-22,'left-retaining-wall')
    box(1465,185,1500,1165,floor,grade-22,'right-retaining-wall')
    # Structural transverse bearing line, separated clear 125 cm portal with supported lintel.
    box(135,845,740,875,floor,grade-22,'storage-bearing-left')
    box(865,845,1465,875,floor,grade-22,'storage-bearing-right')
    box(740,845,865,875,floor+215,grade-22,'storage-door-lintel')
    # Slab edges surround rather than cover the headroom well.
    box(100,150,1500,290,grade-22,grade,'upper-entry-landing')
    box(100,290,730,845,grade-22,grade,'upper-deck-left')
    box(870,290,1500,845,grade-22,grade,'upper-deck-right')
    box(100,845,1500,1200,grade-22,grade,'upper-rear-deck')
    for i in range(16):
        v=290+i*29
        y=grade-((i+1)*260//16)
        if y>floor:
            box(735,v,865,v+29,floor,y,'interior-stair-tread-%02d'%i)
    # Minimum projected grade keeps the independently supported treads above the source.
    # Footings terminate below each tread into the existing approach; no change to grade.
    for i in range(4):
        v=18+i*33
        y=grade-(3-i)*17
        l,h,w,_=support(tile,rect(735,v,865,v+33))
        require(not w and h<y and y-l<=85,"stoop step lost continuous above-grade support")
        box(735,v,865,v+33,math.floor(l)-5,y,'stoop-tread-%02d'%i)
    box(190,1070,590,1125,floor,floor+105,'resident-cellar-shelving','aged-painted-timber')
    box(1190,1070,1390,1125,floor,floor+90,'repair-bench','aged-painted-timber')
    route=[route_point(800,34+33*i,grade-(3-i)*17) for i in range(4)]
    route.append(route_point(800,225,grade))
    route.extend(route_point(800,304+29*i,grade-((i+1)*260//16)) for i in range(16))
    route.extend(route_point(800,v,floor) for v in (810,859,955))
    # Robust stair/landing sweep: overlay solids have no forbidden accepted headroom;
    # every interval widens by player radius with a rise tolerance only for adjacent steps.
    assert_swept_route(local,route,p)
    cut={
        'op':'replace-open-interior-of-natural-surface-in-xz-mask',
        'cut_mask_xz_cm':poly,'chunk':chunk,'natural_record_sha256':natural['raw_sha256'],
        'natural_record_c1_hash':natural['c1_record_hash'],
        'natural_source_extrema_cm':[str(lo),str(hi)],'cut_target_bottom_y_cm':subgrade,
        'max_excavation_depth_cm':str(cut_depth),
        'min_excavation_depth_cm':str(lo-subgrade),
        'boundary_rule':'clip source triangles exactly at mask; outside and original samples immutable; vertical faces backed by perimeter foundation',
        'runtime_state':'not-admitted; terrain replacement, geometry and colliders must publish atomically',
        'foundation_limit':'designed game geometry only; groundwater/geotechnical inputs not represented',
        'standing_water_clearance_cm':DRY_MARGIN,
    }
    return dict(schema='STRATA_A05_DEV_HILLSIDE_PODVAL_V1',parcel_id=parcel,
        assignment_id=row[1],source_street_id=row[3],source_epoch=int(row[6]),
        unmet_housing_before=int(row[9])-int(row[10]),raw_housing_capacity_added=int(row[11]),
        source_nature_sha256=tile.sha,retained_natural_carrier_sha256=CARRIER,
        source_access_strip_natural_extrema_cm=[str(access_lo),str(access_hi)],
        construction_scope='building-local residential storage and repair cellar, not proven historical construction',
        terrain_cut_requirement=cut,placeholder_in_candidate_game=False,
        dry_evidence_scope='A03 surface water geometry + terrain wet/flood flags only; no groundwater claim',
        deck_y_cm=grade,finished_basement_y_cm=floor,clear_height_cm=grade-22-floor,
        source_street_approach_natural_xzy_cm=[(*road,tile.ground(*road)[0]),(*entry,tile.ground(*entry)[0])],
        storage_portal_clear_cm=[125,215],stairs_clear_width_cm=130,
        room_program=['stair-landing','resident-storage-and-repair'],route_xzy_cm=route,
        positions_xzy_cm=positions,triangles_with_material=triangles,
        raw_development_collision_solids=solids)

def is_step(role,rise):
    return 0<rise<=17 and (role.startswith(('interior-stair-tread','stoop-tread')) or
                           role=='upper-entry-landing')

def assert_swept_route(local,route,project):
    X,Z=project(0,0)
    for (x,z,y),(x2,z2,y2) in zip(route,route[1:]):
        require(abs(y-y2)<=17 and x2<=x and z==z2,"nonwalkable step transition")
        u,U=Z-z-32,Z-z+32
        v,V=X-x-32,X-x2+32
        Y=max(y,y2)
        for a,b,c,d,lo,hi,role in local:
            require(max(u,a)>=min(U,c) or max(v,b)>=min(V,d) or
                    max(Y,lo)>=min(Y+211,hi) or is_step(role,hi-Y),
                    "obstructed swept stair clearance")

def build(raw,assignments,carrier):
    require(sha(raw)==SOURCE and sha(assignments)==ASSIGNMENTS and sha(carrier)==CARRIER,
            "unrecognized source archive, assignment or natural carrier")
    selected=[r for r in intake(raw,(-1,0),1,40000)['sites'] if r['parcel_id']==PARCEL]
    require(len(selected)==1,"missing exact parcel")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        tb=archive.read('-1_0/metro.tsv')
        tile=Tile(archive.read('-1_0/nature.bin'),tb.decode().splitlines()[0].split('\t'))
        water_bytes=archive.read('-1_0/water.json')
    require(verify(BytesTable(tb),BytesTable(assignments))>0,"invalid source assignments")
    rows=[r for line in assignments.decode().splitlines()[1:] if (r:=line.split('\t'))[2]==PARCEL]
    require(len(rows)==1,"missing exact causal row")
    out=model(selected[0],rows[0],tile,json.loads(water_bytes),json.loads(carrier))
    out['source_water_sha256']=sha(water_bytes)
    out['content_sha256']=digest(b'STRATA/a05-hillside-podval/v1',out)
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','natural_carrier'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    print(canonical(build(args.archive.read_bytes(),args.assignments.read_bytes(),
                          args.natural_carrier.read_bytes())).decode())
