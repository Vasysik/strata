"""Demand-bound next ensemble using the fixed 37-site successor cohort.

Not runtime admission. Housing envelopes derive from actual site slope and
frontage; the qualifying large demand may generate a supported stepped slab
with a genuine continuous internal stair core. The established block and
AGC2 data are never modified.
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
from export_dev_causal_block import open_cluster, ensure_inside_source
from export_dev_civic_access import build_civic, verify_headroom
from export_dev_exteriors import (
    BytesTable, canonical, check_world_solids, digest, generate, length, positive_overlap,
)
from export_natural_support import support
from verify_seam_approaches import require
from verify_seam_profile import Tile, coords

DEN=1000000
FLOOR=280
OLD="7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119"
INDEX="954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da"


def clipped_site(site,rect):
    a,b,c,d=rect
    corners=[tuple(framework(site,u,vv,numeric=False)) for u,vv in ((a,b),(c,b),(c,d),(a,d))]
    return {**site,"ordered_corners_xz_cm":corners}


def framework(site,u,v,numeric=True):
    ws=((1000-u)*(1000-v),u*(1000-v),u*v,(1000-u)*v)
    coordinates=tuple(sum(p[k]*w for p,w in zip(site["ordered_corners_xz_cm"],ws)) for k in (0,1))
    return coordinates if numeric else tuple(x//DEN for x in coordinates)


class Builder:
    def __init__(self,site,tile):
        self.site=site
        self.tile=tile
        self.vertices=[]
        self.faces=[]
        self.solids=[]
        self.paths=[]
        self.road_waypoints=[]

    def poly(self,rect):
        a,b,c,d=rect
        require(a<c and b<d,"empty massing polygon")
        return [framework(self.site,u,v) for u,v in ((a,b),(c,b),(c,d),(a,d))]

    def exact(self,poly):
        return support(self.tile,[(Fraction(x,DEN),Fraction(z,DEN)) for x,z in poly])

    def solid(self,rect,y0,y1,tag,material):
        a,b,c,d=rect
        if a<c and b<d and y0<y1:
            self.absolute(self.poly(rect),y0,y1,tag,material)

    def absolute(self,poly,y0,y1,tag,material):
        self.solids.append({"kind":"extruded-quad-xzy","role":tag,
                            "corners_xz_numerator_cm":poly,"xz_denominator":DEN,"y_range_cm":[y0,y1]})
        off=len(self.vertices)
        self.vertices.extend((x//DEN,z//DEN,y) for y in (y0,y1) for x,z in poly)
        for a,b,c,d in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            self.faces.extend(((off+a,off+b,off+c,material),(off+a,off+c,off+d,material)))

    def clear(self,rect,y,role):
        self.paths.append((self.poly(rect),y,role))

    def deck(self,f,y0,cut=True):
        u,v,w,t=f
        if not cut:
            self.solid(f,y0-10,y0,"supported-slab","chamfered-concrete-cornice")
            return
        for p in ((u,v,w,200),(u,710,w,t),(u,200,380,710),(630,200,w,710)):
            self.solid(p,y0-10,y0,"core-opening-slab","chamfered-concrete-cornice")

    def front_apron(self,sill,street,all_other_lots):
        road=self.site["road_attachment_xz_cm"]
        geo=[x*DEN for x in road]
        destination=framework(self.site,500,80)
        doorway=framework(self.site,500,0)
        require(all(abs(a*DEN-b)<=DEN for a,b in zip(self.site["entrance_xz_cm"],doorway)),
                "frontage ownership/door line differs")
        axis=tuple(b-a for a,b in zip(geo,destination))
        elong=math.isqrt(sum(x*x for x in axis))//DEN
        side=tuple(b-a for a,b in zip(*self.site["ordered_corners_xz_cm"][:2]))
        a,b=map(coords,street[5].split(";"))
        line=(b[0]-a[0],b[1]-a[1])
        road_width=int(street[4])
        first=(1000*(road_width//2+5)+elong-1)//elong
        require(0<first<1000,"street width consumes front stairs")
        def xy(t,k):
            return tuple(x+d*t//1000+s*k*1000 for x,d,s in zip(geo,axis,side))
        for k in (-40,40):
            x,z=xy(first,k)
            sep=abs(line[0]*(z-a[1]*DEN)-line[1]*(x-a[0]*DEN))
            require(4*sep*sep>=road_width**2*DEN**2*(line[0]**2+line[1]**2),"front stair intrudes into source street")
        toe,wet=self.tile.ground(*(Fraction(v,DEN) for v in xy(first,0)))
        require(not wet and sill>toe,"front stair toe is not supported")
        self.road_waypoints.append([*xy(first,0),toe,"surveyed-street-edge"])
        count=(sill-toe+14)//15
        edge=[self.tile.ground(*(Fraction(v,DEN) for v in xy(first,k))) for k in (-40,40)]
        require(all(not wet for _,wet in edge),"outside toe width is not dry")
        last=toe
        stairs=[]
        for i in range(count):
            l=first+(1000-first)*i//count
            r=first+(1000-first)*(i+1)//count
            run=elong*(r-l)//1000
            top=toe+(sill-toe)*(i+1)//count
            require(run>=28 and 0<top-last<=15,"front stair fails riser or tread")
            if i==0:
                require(top-min(y for y,_ in edge)<=15,"first tread is too high across the road-edge width")
            poly=[xy(l,-40),xy(l,40),xy(r,40),xy(r,-40)]
            lo,hi,wet,area=self.exact(poly)
            require(not wet and area>0 and hi<top and not any(positive_overlap(poly,p) for p in all_other_lots),
                    "front stair not dry or crosses another real parcel")
            self.absolute(poly,math.floor(lo)-4,top,"frontage-bearing-tread","stained-cast-concrete")
            self.paths.append((poly,top,"frontage-tread"))
            stairs.append({"run_cm":run,"rise_cm":top-last})
            self.road_waypoints.append([*xy((l+r)//2,0),top,"frontage-tread"])
            last=top
        require(last==sill,"front apron does not meet threshold")
        return stairs


def visible_facade(g,f,level,sill):
    a,b,c,d=f
    bottom=sill+level*FLOOR
    top=bottom+FLOOR-10
    uguard,vguard=12,14
    def slice_axis(lo,hi):
        middle=(lo+hi)//2
        span=max(118,(hi-lo)//6)
        return lo,middle-span//2,middle+span//2,hi
    ps=slice_axis(a,c)
    for v in (b,d-vguard):
        for i,j in ((ps[0],ps[1]),(ps[2],ps[3])):
            g.solid((i,v,j,v+vguard),bottom,top,"frontage-panel-bearing","aged-split-panel")
        lower=bottom if level==0 and v==b else bottom+85
        upper=bottom+220
        g.solid((ps[1],v,ps[2],v+vguard),bottom,lower,"parapet","stained-cast-concrete")
        g.solid((ps[1],v,ps[2],v+vguard),upper,top,"lintel-panel","aged-split-panel")
    ss=slice_axis(b+vguard,d-vguard)
    for u in (a,c-uguard):
        for i,j in ((ss[0],ss[1]),(ss[2],ss[3])):
            g.solid((u,i,u+uguard,j),bottom,top,"side-panel-bearing","pale-weathered-concrete")
        g.solid((u,ss[1],u+uguard,ss[2]),bottom,bottom+85,"side-reveal","pale-weathered-concrete")
        g.solid((u,ss[1],u+uguard,ss[2]),bottom+218,top,"side-lintel","aged-split-panel")


def heavy_housing(site,event,base,tile,street,other_lots):
    # The source authorizes demand and lot, not a fake timestamp, new
    # historical event, or certified concrete strength. Era bounds below
    # are explicit development geometry assumptions.
    du,dv=length(*site["ordered_corners_xz_cm"][:2]),length(site["ordered_corners_xz_cm"][0],site["ordered_corners_xz_cm"][3])
    assigned=int(event[11])
    available_area=du*dv*8//10-280000
    density_need=(assigned*200000+available_area-1)//available_area
    height_limit=int(event[15])*28//10
    floors=min(density_need,height_limit//FLOOR)
    require(floors>base["decision"]["levels"] and du>=1600 and dv>=1450,"no defensible additional floors")
    b=Builder(site,tile)
    base_plate=(20,80,980,920)
    g_lo,g_hi,g_wet,g_area=b.exact(b.poly(base_plate))
    require(not g_wet and g_area>0 and g_hi-g_lo<=120,"large base exceeds exact dry support")
    sill=math.ceil(g_hi)+10
    left=tile.ground(*framework(site,170,500,False))[0]
    right=tile.ground(*framework(site,830,500,False))[0]
    first_break=max(2,floors//2)
    second_break=max(first_break+1,floors-2)
    if left<=right:
        middle=(155,100,930,900)
        high=(250,100,900,875)
    else:
        middle=(70,100,845,900)
        high=(100,100,750,875)
    profile=[base_plate if k<first_break else middle if k<second_break else high for k in range(floors)]
    require(all(v<=120 and t>=800 and u<370 and w>640 for u,v,w,t in profile),
            "stepped floors conflict with central supported access")
    b.deck(base_plate,sill,False)
    for u,v in ((80,150),(860,150),(80,805),(860,805)):
        sq=(u,v,u+60,v+60)
        lo,hi,wet,aa=b.exact(b.poly(sq))
        require(not wet and aa>0 and hi<=sill-10,"large slab not supported by natural foundations")
        b.solid(sq,math.floor(lo)-5,sill-10,"bearing-pier","dark-retaining-concrete")
    for level,f in enumerate(profile):
        visible_facade(b,f,level,sill)
        if level>0:
            previous=profile[level-1]
            # Older floor slab continues to become a genuine roof terrace
            # when the next floor steps in. Its exact openings stay aligned.
            b.deck(previous,sill+level*FLOOR)
    b.deck(profile[-1],sill+floors*FLOOR,False)
    # Continuous central wall above the ground slab makes both alternating
    # flights supported without occupying either circulation lane.
    b.solid((480,200,530,710),sill,sill+floors*FLOOR-10,"central-continuous-bearing","dark-retaining-concrete")
    stairs=[]
    internal_waypoints=[[*framework(site,500,80),sill,"front-door"],
                        [*framework(site,500,165),sill,"ground-landing"]]
    flips=((380,480),(530,630))
    for k in range(floors-1):
        a,c=flips[k%2]
        base_y=sill+k*FLOOR
        low,vtop=(200,710) if k%2==0 else (710,200)
        prior=base_y
        fit=max(1,(FLOOR+14)//15)
        dims=[]
        for j in range(fit):
            va=low+(vtop-low)*j//fit
            vb=low+(vtop-low)*(j+1)//fit
            t0,t1=min(va,vb),max(va,vb)
            y=base_y+FLOOR*(j+1)//fit
            run=dv*(t1-t0)//1000
            require(run>=28 and 0<y-prior<=15,"open-core stair dimension failed")
            slab=(a,t0,c,t1)
            b.solid(slab,max(base_y,prior-5),y,"wall-bearing-stair-tread","stained-cast-concrete")
            b.clear((a+5,t0,c-5,t1),y,"internal-tread")
            dims.append([y-prior,run])
            internal_waypoints.append([*framework(site,(a+c)//2,(t0+t1)//2),y,"internal-tread"])
            prior=y
        stairs.append(dims)
        next_y=sill+(k+1)*FLOOR
        landing_v=760 if k%2==0 else 165
        internal_waypoints.extend([
            [*framework(site,(a+c)//2,landing_v),next_y,"flight-exit"],
            [*framework(site,580 if k%2==0 else 430,landing_v),next_y,"shared-turn-landing"],
        ])
    for k,f in enumerate(profile):
        u,v,w,t=f
        y=sill+k*FLOOR
        require(dv*(200-v)//1000>=120 and dv*(t-710)//1000>=120,"core landing too short")
        b.clear((380,v+17,630,200),y,"front-common-landing")
        b.clear((380,710,630,t-17),y,"rear-common-landing")
    b.clear((448,80,552,200),sill,"open-housing-front-door")
    road_steps=b.front_apron(sill,street,other_lots)
    check_world_solids(b.solids)
    verify_headroom(b.paths,b.solids)
    effective=sum(((p[2]-p[0])*(p[3]-p[1])*du*dv//1000000-280000)//200000 for p in profile)
    decision={
        "parcel_id":site["parcel_id"],"assignment_id":event[1],"purpose":"housing",
        "scope":"dev morphology based on observed need; no canonical historical state",
        "street_id":site["street_id"],"source_epoch":int(event[6]),
        "source_nature_sha256":tile.sha,"grammar":"late-stepped-heavy-panel-slab",
        "levels":floors,"plates_local_coordinates":profile,"assigned_capacity_raw":assigned,
        "modeled_unserved_capacity_raw":max(0,assigned-effective),
        "observed_need":int(event[9]),"observed_previous_capacity":int(event[10]),
        "body_clearance_cm":[du*90//1000,210],
        "no_fill_cut":True,"road_steps":road_steps,"internal_stairs_rise_run_cm":stairs,
        "exact_clearance_rectangle_count":len(b.paths),
        "clearance_rectangles":[{"xz_numerator_cm":p,"floor_cm":y,"role":r} for p,y,r in b.paths],
        "proposed_walk_waypoints_xz_numerator_y_cm":b.road_waypoints+internal_waypoints,
        "xz_denominator":DEN,
        "structural_scope":"geom checked core bearing contacts and individual piers; no structural certification",
        "support_terrain_extrema_cm":[str(g_lo),str(g_hi)],
    }
    decision["decision_id"]=digest(b"STRATA/a00-dev-stepped-heavy-housing/v1",decision)
    return {"parcel_id":site["parcel_id"],"decision":decision,"positions_xzy_cm":b.vertices,
            "triangles_with_material":b.faces,"raw_development_collision_solids":b.solids,
            "draw_double_sided":True,"a05_admission":None,"a07_admission":None}


def compact_massing(site,event,base,tile):
    side=site["ordered_corners_xz_cm"]
    du,dv=length(*side[:2]),length(side[0],side[3])
    purpose=site["organic_purpose"]
    need=int(event[9])-int(event[10])
    capacity=int(event[11])
    require(need>0,"no real demand for revised form")
    # Keep authored frontage and position exact. The rear ground strip is
    # not replaced with a fake park: this is a real unbuilt part of the lot.
    rear=tile.ground(*framework(site,500,850,False))[0]
    front=tile.ground(*framework(site,500,80,False))[0]
    relief=abs(rear-front)
    if purpose=="housing":
        ideal=925 if capacity<20 else 590
        ideal=min(995,ideal+min(130,2*relief)+(20 if need<capacity*3 else 0))
        choices=tuple(sorted({ideal,ideal+20,ideal+45,ideal+80,900,930,950,980,995} & set(range(550,996))))
    else:
        ideal=min(800,575+min(185,2*relief)+(35 if need<capacity*3 else 0))
        choices=tuple(sorted({ideal,ideal+25,ideal+60,720,810,900}))
    chosen=[]
    for depth_frac in choices:
        r=(4,3,996,depth_frac)
        try:
            built=generate(clipped_site(site,r),event,tile)
            if built["decision"]["levels"]!=base["decision"]["levels"]:
                continue
            chosen=(built,r)
            break
        except ValueError:
            continue
    require(chosen,"no usable slope-driven longitudinal lot design")
    built,rect=chosen
    d=built["decision"]
    d["old_decision_id"]=base["decision"]["decision_id"]
    d["unbuilt_rear_depth_cm"]=dv*(1000-rect[3])//1000
    d["source_rear_minus_front_elevation_cm"]=rear-front
    d["nominal_requested_depth_frac_per_mille"]=ideal
    d["actual_depth_frac_per_mille"]=rect[3]-rect[1]
    d["revised_massing_scope"]="narrower on-lot footprint from frontage; exact geometry only, not occupied interior"
    d["decision_id"]=digest(b"STRATA/a00-dev-longitudinal-mass/v1",{k:v for k,v in d.items() if k!="decision_id"})
    return built


def open_ensemble(raw,tsv,index_bytes):
    import json
    require(hashlib.sha256(index_bytes).hexdigest()==INDEX,"wrong verified cohort source index")
    indices=json.loads(index_bytes)
    require(indices["cluster_content_sha256"]==OLD,"index is not original verified 37-lot cohort")
    roster={r["parcel_id"]:r for r in indices["parcels"]}
    meta,load,sites=open_cluster(raw,tsv)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        prefix="-1_0/"
        table=z.read(prefix+"metro.tsv")
        tile=Tile(z.read(prefix+"nature.bin"),table.decode().splitlines()[0].split("\t"))
    require(verify(BytesTable(table),BytesTable(tsv))>0,"no native assignments")
    events={r[2]:r for line in tsv.decode().splitlines()[1:] if (r:=line.split("\t"))}
    rows=[line.split("\t") for line in table.decode().splitlines()[1:]]
    streets={r[2]:r for r in rows if r[0]=="S"}
    polygons={r[2]:[(x*DEN,z*DEN) for x,z in map(coords,r[7].split(";"))] for r in rows if r[0]=="L"}

    def fetch(parcel):
        require(parcel in roster and parcel in sites,"off-cohort architectural request")
        prior=load(parcel)
        require(hashlib.sha256(canonical(prior)).hexdigest()==roster[parcel]["raw_sha256"],
                "source parcel baseline differs")
        record=events[parcel]
        if record[7]=="public":
            civic=build_civic(raw,tsv)
            require(civic["parcel_id"]==parcel,"wrong distinct real civic layering")
            require(civic["content_sha256"]=="54f525de4898f770323e98795b75b32b5896bcd1b6aaecbfc36edf24c820c393",
                    "unexpected civic morphology revision")
            return civic,"terraced-public-with-outdoor-access"
        if record[7]=="housing" and int(record[6])>=3 and int(record[11])>=84:
            g=heavy_housing(sites[parcel],record,prior,tile,streets[record[3]],
                            [x for p,x in polygons.items() if p!=parcel])
            ensure_inside_source(sites[parcel]["ordered_corners_xz_cm"],
                                 [s for s in g["raw_development_collision_solids"] if s["role"]!="frontage-bearing-tread"])
            return g,"late-stepped-heavy-panel-slab"
        g=compact_massing(sites[parcel],record,prior,tile)
        ensure_inside_source(sites[parcel]["ordered_corners_xz_cm"],g["raw_development_collision_solids"])
        return g,"elongated-workshop" if record[7]=="workshop" else "longitudinal-panel-with-open-rear"

    return meta,roster,load,fetch


def build_ensemble(raw,tsv,index_bytes):
    meta,roster,old,load=open_ensemble(raw,tsv,index_bytes)
    forms={}
    rejected={}
    for p in sorted(roster):
        try:
            draft,kind=load(p)
            forms[p]={"kind":kind,"draft":draft}
        except ValueError as exc:
            rejected[p]=str(exc)
    shared_aprons=[s for v in forms.values() if v["kind"] in ("late-stepped-heavy-panel-slab","terraced-public-with-outdoor-access")
                   for s in v["draft"]["raw_development_collision_solids"]]
    check_world_solids(shared_aprons)
    elevation=lambda b:max(p[2] for p in b["positions_xzy_cm"])-min(p[2] for p in b["positions_xzy_cm"])
    def aspect(b):
        foot=b.get("decision",{}).get("footprint_xz_cm")
        if not foot:return 0
        u,v=length(foot[0],foot[1]),length(foot[0],foot[3])
        return max(u,v)*1000//min(u,v)
    old_forms={p:old(p) for p in roster}
    fronts=[v["draft"].get("decision",{}).get("unbuilt_rear_depth_cm",0) for v in forms.values()]
    stats={"distinct_forms":dict(Counter(v["kind"] for v in forms.values())),
           "floor_counts":dict(Counter(v["draft"].get("decision",{}).get("levels",1) for v in forms.values())),
           "new_vertical_extent_cm":sorted({elevation(v["draft"]) for v in forms.values()}),
           "old_vertical_extent_cm":sorted({elevation(b) for b in old_forms.values()}),
           "old_elongated_footprints_ge_1500_permille":sum(aspect(b)>=1500 for b in old_forms.values()),
           "new_elongated_footprints_ge_1500_permille":sum(aspect(v["draft"])>=1500 for v in forms.values()),
           "preserved_unbuilt_rear_site_count":sum(x>0 for x in fronts),
           "maximum_unbuilt_rear_depth_cm":max(fronts,default=0),
           "triangles":sum(len(v["draft"]["triangles_with_material"]) for v in forms.values()),
           "raw_solids":sum(len(v["draft"]["raw_development_collision_solids"]) for v in forms.values()),
           "old_site_count":len(roster),"new_site_count":len(forms)}
    pack={"schema":"STRATA_A00_DEV_HEAVY_ENSEMBLE_V1","source_index_sha256":INDEX,
          "old_cluster_content_sha256":OLD,"context":meta,"stats":stats,"rejected":rejected,
          "forms":forms,"a05_admitted":False,"physics_accepted":False}
    pack["content_sha256"]=digest(b"STRATA/a00-dev-heavy-ensemble/v1",pack)
    return pack


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("--source-index",type=Path,default=Path(__file__).with_name("agc2-cluster-index.json"))
    p.add_argument("--parcel",help="emit one admitted-source experimental parcel without generating the whole block")
    args=p.parse_args()
    material=(args.archive.read_bytes(),args.assignments.read_bytes(),args.source_index.read_bytes())
    if args.parcel:
        _,_,_,load=open_ensemble(*material)
        result,_=load(args.parcel)
    else:
        result=build_ensemble(*material)
    print(canonical(result).decode())
