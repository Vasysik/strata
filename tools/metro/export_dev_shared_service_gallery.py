"""Geometrically supported service gallery for two real source-bound homes.

Versioned replacement of the historical prototypes only. This does not edit,
or claim attachment to, the installed AGC4 housing/interior solids.
"""
import argparse
from fractions import Fraction
from itertools import combinations
import hashlib
import json
import math
from pathlib import Path

from export_dev_exteriors import canonical, check_world_solids, digest
from export_dev_heavy_ensemble import DEN, framework
from export_dev_historical_archetypes import SourceWorld
from export_dev_local_alignment import Source, cells, positive, route, smooth, swept
from export_natural_support import support
from verify_seam_approaches import require
from verify_seam_profile import coords

REGION=(-1,0)
INDEX_SHA="954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da"
SCHEMA="STRATA_A00_DEV_SERVICE_GALLERY_V1"
WIDTH=240
CLEAR=211


def rectangle(poly,den=1):
    xs,zs=zip(*poly)
    a,b,c,d=Fraction(min(xs),den),Fraction(min(zs),den),Fraction(max(xs),den),Fraction(max(zs),den)
    require(set((Fraction(x,den),Fraction(z,den)) for x,z in poly)==set(corners(a,b,c,d)),
            "design requires exact axis-aligned lot/wall faces")
    return a,b,c,d


def corners(a,b,c,d):
    return [(a,b),(c,b),(c,d),(a,d)]


def box(s):
    require(s["xz_denominator"]==DEN,"unexpected collision projection denominator")
    return (*rectangle(s["corners_xz_numerator_cm"],DEN),*s["y_range_cm"])


def intersects(a,b):
    return all(max(a[i],b[i])<min(a[j],b[j]) for i,j in ((0,2),(1,3),(4,5)))


def subtract(a,b):
    """Return disjoint remainder of an exact rectangular solid after subtraction."""
    if not intersects(a,b):
        return [a]
    x,z,X,Z,y,Y=a
    ax,az,AX,AZ,ay,AY=(max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3]),
                        max(a[4],b[4]),min(a[5],b[5]))
    pieces=[(x,z,ax,Z,y,Y),(AX,z,X,Z,y,Y),(ax,z,AX,az,y,Y),(ax,AZ,AX,Z,y,Y),
            (ax,az,AX,AZ,y,ay),(ax,az,AX,AZ,AY,Y)]
    return [r for r in pieces if r[0]<r[2] and r[1]<r[3] and r[4]<r[5]]


def as_solid(bounds,role):
    a,b,c,d,l,h=bounds
    require(a<c and b<d and l<h and all(Fraction(x)*DEN==int(Fraction(x)*DEN) for x in (a,b,c,d)),
            "invalid exact axis box")
    return {"kind":"extruded-quad-xzy","role":role,"xz_denominator":DEN,
            "corners_xz_numerator_cm":[[int(x*DEN),int(z*DEN)] for x,z in corners(a,b,c,d)],
            "y_range_cm":[l,h]}


def mesh(solids,tags):
    vertices=[]
    faces=[]
    for r,tag in zip(solids,tags,strict=True):
        pts=r["corners_xz_numerator_cm"]
        n=len(vertices)
        vertices.extend((x//DEN,z//DEN,y) for y in r["y_range_cm"] for x,z in pts)
        require(len(set(vertices[n:]))==8,"quantization collapsed source primitive")
        for a,b,c,d in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            faces.extend(((n+a,n+b,n+c,tag),(n+a,n+c,n+d,tag)))
    return {"raw_development_collision_solids":solids,"positions_xzy_cm":vertices,"triangles_with_material":faces,
            "draw_double_sided":True}


def site(src,parcel):
    s=src.source(*REGION)
    return next(x for x in src.world.sites(*s[-1][parcel])["sites"] if x["parcel_id"]==parcel)


def select(src,index):
    pool=[]
    rows=src.source(*REGION)[4]
    for member in index["parcels"]:
        p=member["parcel_id"]
        event=rows[p]
        if event[7]!="housing" or int(event[11])<32:
            continue
        lot=site(src,p)
        poly=lot["ordered_corners_xz_cm"]
        if len({x for x,_ in poly})!=2 or len({z for _,z in poly})!=2:
            continue
        pool.append((rectangle(poly),lot,event))
    pairs=[]
    for aa,bb in combinations(pool,2):
        ((a,b,A,B),south,r),((c,d,C,D),north,q)=sorted((aa,bb),key=lambda it:it[0][1])
        x=south["entrance_xz_cm"][0]
        if south["entrance_xz_cm"][1]!=b or north["entrance_xz_cm"][1]!=D:
            continue
        if not 150<=d-B<=550 or north["entrance_xz_cm"][0]!=x:
            continue
        if min(A,C)-max(a,c)<850 or r[6]==q[6] or max(int(r[11]),int(q[11]))<80:
            continue
        require(south["district"]==north["district"],"cross-district unlike porch assumptions")
        pairs.append((d-B,south["parcel_id"],north["parcel_id"],(south,north)))
    return [pair[-1] for pair in sorted(pairs)]


def check_portal(skin,gap,x,sill):
    bounds=(x-92,gap[0],x+92,gap[1],sill,sill+CLEAR)
    require(not any(intersects(bounds,box(s)) for s in skin),"served portal or landing obstructed")


def revise(building,front,sill,x,rearward,lot,plate):
    proto=building["prototype"]
    solids=proto["raw_development_collision_solids"]
    require(len(proto["triangles_with_material"])==12*len(solids),"missing per-solid render reconciliation")
    width=WIDTH//2
    q=plate["stair_core_and_lift_opening_local"][0]
    u,v,U,V=q
    core_edge=[Fraction(framework(lot,j,V)[1],DEN) for j in (u,U)]
    require(core_edge[0]==core_edge[1],"unsurveyed stair-core landing edge")
    inner=(math.floor(core_edge[0])-40 if rearward<0 else math.ceil(core_edge[0])+40)
    require(400<abs(inner-front)<1200,"no continuous rear common aisle to reserved core")
    # Intentionally cut superseded central ground-independent rear window and
    # spandrel; accepted old city keeps old aperture and prior mesh.
    cut=(x-width,min(front-rearward*19,front),x+width,max(front-rearward*19,front),
         sill,sill+222)
    out=[]
    tags=[]
    obsolete=[]
    for idx,s in enumerate(solids):
        tag=proto["triangles_with_material"][idx*12][-1]
        bounds=box(s)
        if not intersects(bounds,cut):
            out.append(s)
            tags.append(tag)
            continue
        require(s["role"] in {"serial-panel-pier","serial-panel-spandrel","serial-panel-lintel","inset-window-glazing"},
                "do not cut structural deck/core or unsupported material")
        obsolete.append(idx)
        for atom in subtract(bounds,cut):
            out.append(as_solid(atom,"joint-revised-"+s["role"]))
            tags.append(tag)
    require(obsolete,"no documented adjacent rear aperture to supplant")
    side_tags="aged-grey-shared-service-partition"
    for L,R in ((x-width-12,x-width),(x+width,x+width+12)):
        out.append(as_solid((L,min(inner,front-rearward*19),R,max(inner,front-rearward*19),
                             sill,sill+220),"common-vestibule-boundary"))
        tags.append(side_tags)
    check_portal(out,sorted((front,inner)),x,sill)
    floor=(x-92,min(inner,front),x+92,max(inner,front),sill-2,sill)
    coverage=0
    for full in map(box,out):
        if full[5]==sill and full[4]<=sill-2:
            a,b,c,d,*_=full
            coverage+=max(0,min(c,floor[2])-max(a,floor[0]))*max(0,min(d,floor[3])-max(b,floor[1]))
    require(coverage==(floor[2]-floor[0])*(floor[3]-floor[1]),"common landing floor lacks exact support")
    return {**mesh(out,tags),"source_prototype_content_sha256":building["content_sha256"],
            "superseded_solid_ordinals":obsolete,"construction_program":"common service vestibule, not private room",
            "private_apartment_program_present":False,"witness_xzy_cm":[x,inner,sill],
            "interior_joint":"on actual first-upper floor deck at reserved stair-core landing edge; vertical stair is not emitted or admitted"}


class Ground(Source):
    def __init__(self,archive,sky):
        super().__init__(archive,(-1,0),(0,0))
        self.sky=tuple(box(s) for s in sky)

    def deny(self,a,b):
        if a==b:return "zero length"
        p=swept(a,b,60)
        dx,dz=b[0]-a[0],b[1]-a[1]
        ll=dx*dx+dz*dz
        ground=self.tiles[REGION]
        low,high,wet,_=support(ground,p)
        if wet:return "wet native ground"
        if any(positive(p,k) for key in cells(p) for lot,k in self.lots.get(key,())):
            return "authored lot footprint"
        for key in cells(p):
            for k,_,gx,gz,w in self.triangles(key):
                if not positive(p,k):continue
                if w or (gx*dx+gz*dz)**2*1000**2>(120*10000)**2*ll:
                    return "native longitudinal grade"
        x,z=zip(*p)
        for fixed in self.sky:
            if max(min(x),fixed[0])<min(max(x),fixed[2]) and max(min(z),fixed[1])<min(max(z),fixed[3]):
                sky_poly=corners(*fixed[:4])
                if positive(p,sky_poly) and high+CLEAR>fixed[4]:
                    return "gallery prevents ground clearance"
        return None


def between_support(tile,p):
    low,high,wet,area=support(tile,p)
    require(area>0 and not wet,"support falls on wet/absent original terrain")
    return low,high


def generate(src,ls):
    south,north=ls
    ids=[s["parcel_id"] for s in ls]
    events=[src.source(*REGION)[4][p] for p in ids]
    require(int(events[0][6])!=int(events[1][6]),"no ordered source phase")
    stage=max(int(e[6]) for e in events)
    buildings=[src.load(*REGION,p) for p in ids]
    chosen=[b["interior_handoff"]["floor_plates"][1] for b in buildings]
    boxes=[rectangle(p["polygon_xz_numerator_cm"],DEN) for p in chosen]
    x=south["entrance_xz_cm"][0]
    left,right=x-WIDTH//2,x+WIDTH//2
    near,far=boxes[0][3],boxes[1][1]
    require(near.denominator==far.denominator==1,"fractional frontage unsupported by centimeter footsteps")
    near,far=int(near),int(far)
    require(350<=far-near<=800 and all(b[0]+250<=left<right<=b[2]-250 for b in boxes),
            "unsupported span or missing generous rear wall cheeks")
    y,Y=(p["floor_y_cm"] for p in chosen)
    rise=Y-y
    require(30<=rise<=76,"incompatible floor rise")
    n=(rise+16)//17
    landing=115
    tread=30
    join=near+landing+n*tread
    require(far-join>=115,"missing upper landing")
    tile,_,_,streets,_,_=src.source(*REGION)
    prism_xz=corners(left,near,right,far)
    for member_rows in src.world.region(*REGION)[4].values():
        for r in member_rows:
            if r[2] not in ids:
                require(not positive(prism_xz,list(map(coords,r[7].split(";")))),
                        "elevated link projects into a third authored lot")
    for segment in streets.values():
        a,b=map(coords,segment[5].split(";"))
        require(not positive(prism_xz,swept(a,b,int(segment[4])//2)),
                "proposed residential gallery projects over a source street")
    overlay=[]
    tags=[]
    steps=[]
    waypoints=[]

    def append(r,lo,hi,role,material):
        overlay.append(as_solid((*r,lo,hi),role))
        tags.append(material)

    # Screened, open-sided elevated deck and independent paired posts on the
    # exact two real lot setbacks; no dependence on a speculative old wall.
    z=near
    next_z=z+landing
    steps.append((z,next_z,y))
    for i in range(n):
        z=near+landing+i*tread
        steps.append((z,z+tread,y+rise*(i+1)//n))
    steps.append((join,far,Y))
    beam_top=y-18
    beam_bottom=beam_top-23
    rail_mounts=((left,left+26),(right-26,right))
    for u,v in rail_mounts:
        append((u,near,v,far),beam_bottom,beam_top,"continuous-gallery-stringer","weathered-steel-stringer")
    for z,Z,h in steps:
        for u,v in rail_mounts:
            if h-18>beam_top:
                append((u,z,v,Z),beam_top,h-18,"rise-bearing-bracket","weathered-steel-stringer")
        append((left,z,right,Z),h-18,h,"supported-gallery-bearing-deck","aged-pressed-steel-deck")
        for u,v in ((left,left+14),(right-14,right)):
            append((u,z,v,Z),h,h+108,"drying-gallery-side-screen","aged-perforated-steel")
        waypoints.append((x,(z+Z)/2,h))
    bearing=[]
    for parent,(z,Z) in zip(ls,((near+28,near+58),(far-58,far-28))):
        for u,v in rail_mounts:
            pp=(u,z,v,Z)
            lo,hi=between_support(tile,corners(*pp))
            require(hi<beam_bottom and beam_bottom-lo<=560,"outside geometric portal-post height")
            lx,lz,LX,LZ=rectangle(parent["ordered_corners_xz_cm"])
            require(all(lx<=i<=LX and lz<=j<=LZ for i,j in corners(*pp)),
                    "post must bear within the corresponding authored parent lot")
            append(pp,math.floor(lo)-5,beam_bottom,"ground-bearing-gallery-post","aged-painted-load-post")
            bearing.append({"source_parcel_id":parent["parcel_id"],"ground_extrema_cm":[str(lo),str(hi)],
                            "direct_stringer_contact_cm":beam_bottom,"oriented_post_ordinal":len(overlay)-1})
    gap_mid=(rectangle(south["ordered_corners_xz_cm"])[3]+rectangle(north["ordered_corners_xz_cm"])[1])//2
    clear_rect=(left,gap_mid-60,right,gap_mid+60)
    lo,hi=between_support(tile,corners(*clear_rect))
    low_deck=min(box(s)[4] for s in overlay if s["role"]=="supported-gallery-bearing-deck" and
                 box(s)[1]<gap_mid+60 and box(s)[3]>gap_mid-60)
    low_deck=min(low_deck,beam_bottom)
    require(low_deck-hi>=CLEAR,"insufficient ground underpass height")
    parts=[revise(b,f,h,x,s,l,p) for b,f,h,s,l,p in zip(buildings,(near,far),(y,Y),(1,-1),ls,chosen)]
    merged=overlay+[v for p in parts for v in p["raw_development_collision_solids"]]
    check_world_solids(merged)
    occupied=[box(s) for s in overlay]
    for station,(z,Z,h) in zip(waypoints,steps):
        require(not any(intersects(s,(x-33,z,x+33,Z,h,h+CLEAR)) for s in occupied),
                "obstructed service-gallery path")
    require(all(0<=b[2]-a[2]<=17 for a,b in zip(waypoints,waypoints[1:])),"unsafe modeled riser")
    sky=Ground(src.world.raw,overlay)
    down=((left-200,gap_mid),(right+200,gap_mid))
    require(not sky.deny(*down),"no real preserved ground path under this gallery")
    a=south["road_attachment_xz_cm"]
    b=north["road_attachment_xz_cm"]
    alternative,count=route(sky,a,b,True,(a[1]-1500,b[1]+1500),(x-6000,x+6000),100,4000)
    require(alternative,"no ground alternative between authentic frontages")
    alternative=smooth(sky,alternative)
    require(all(not sky.deny(p,q) for p,q in zip(alternative,alternative[1:])),"unverified ground reroute")
    paths=[parts[0]["witness_xzy_cm"],*map(list,waypoints),parts[1]["witness_xzy_cm"]]
    out={"schema":SCHEMA,"assignment_epoch_chronology":[int(e[6]) for e in events],
         "separate_modeled_link_epoch":stage,"same_measured_site":REGION,
         "source_planning_context":buildings[0]["source_planning_context"],
         "source_nature_sha256":tile.sha,
         "reference_only":"https://search.rsl.ru/ru/record/01007013639",
         "support_program":"shared drying + household repair distribution; no original service event",
         "participants":{p:{"assignment_id":e[1],"raw_assigned_capacity":int(e[11]),
                             "observed_unmet_capacity":int(e[9])-int(e[10]),"modeled_revision":part}
                         for p,e,part in zip(ids,events,parts)},
         "original_installed_runtime_unchanged":True,"elevated_clear_witness_xzy_cm":paths,
         "geometry":mesh(overlay,tags),"door_span_cm":str(far-near),"rise_cm":rise,
         "verified_parcel_bearing_paths":bearing,"tread_depth_cm":tread,"clear_width_between_screens_cm":WIDTH-28,
         "clear_underpass_cm":str(Fraction(low_deck)-hi),"ground_underpass_xz_cm":down,
         "alternative_frontage_route_xz_cm":alternative,"alternative_expansion_count":count,
         "alternative_frontage_planar_length_cm":sum(math.isqrt((u-x)**2+(v-z)**2)
                                                    for (x,z),(u,v) in zip(alternative,alternative[1:])),
         "no_physical_game_pass":True,
         "scope":"separate common-space prototype; no verified private/interior access, published runtime, documented historic retrofit or building-code claim"}
    out["content_sha256"]=digest(b"STRATA/a00-service-gallery/dev1",out)
    return out


def build(raw,assign,index_raw):
    require(hashlib.sha256(index_raw).hexdigest()==INDEX_SHA,"unverified cohort source index")
    src=SourceWorld(raw,{REGION:assign})
    rejected=[]
    for a,b in select(src,json.loads(index_raw)):
        try:
            out=generate(src,(a,b))
        except ValueError as e:
            rejected.append([a["parcel_id"],b["parcel_id"],str(e)])
        else:
            return {"selected":out,"rejected":rejected}
    raise ValueError("no supported shared link: "+str(rejected))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("west_index",type=Path)
    a=p.parse_args()
    print(canonical(build(*(f.read_bytes() for f in (a.archive,a.assignments,a.west_index)))).decode())
