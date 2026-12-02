"""Source-driven STRATA Soviet-design-inspired envelopes (noncanonical DEV).

Rule dimensions are explicit game model parameters, not catalogue copies.
Norm checks are edition-tagged design obligations, never approval or compliance.
"""
import argparse
from fractions import Fraction
from functools import lru_cache
import hashlib
import math
from pathlib import Path

from audit_lot_assignments import verify
from export_dev_adjacent_source import ARCHIVE_SHA, World
from export_dev_causal_block import ensure_inside_source, model_public
from export_dev_exteriors import BytesTable, canonical, check_world_solids, digest, length, road_access
from export_dev_heavy_ensemble import Builder, DEN, framework
from export_natural_support import area2
from verify_seam_approaches import require

SOURCE={
    "early-decree": "https://docs.historyrussia.org/ru/nodes/257933",
    "early-local-project": "https://eclipse.uacg.bg/catalog/view/GZ7NI248YW",
    "early-serial-album": "https://rusneb.ru/catalog/000200_000018_rc_4738689/",
    "late-serial-album": "https://www.mosarchinform.ru/archiv/p2_articleid/12184",
    "civic-terrace-archive": "https://www.mos.ru/upload/documents/files/6855/AKTGIKENPDKosigina172korpys.pdf#page=16",
    "housing-62": "https://meganorm.ru/Data2/1/4293800/4293800719.htm",
    "housing-71-star": "https://search.rsl.ru/ru/record/01007605423",
    "public-72": "https://search.rsl.ru/ru/record/01008316369",
}
ARCHETYPES={
    "early_serial_walkup": ("early-decree","early-local-project","early-serial-album","housing-62"),
    "late_sectional_recessed": ("late-serial-album","housing-71-star"),
    "terrain_pavilion": ("civic-terrace-archive","public-72"),
}
PINS={(-1,0):"941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63",
      (0,0):"4a1ef459d24114a1ae978749cd6420fe80889df8ea2c9b84ecda934f02f399a2"}
SCHEMA="STRATA_A00_DEV_HISTORICAL_ARCHETYPES_V1"


class SourceWorld:
    def __init__(self,archive,assignments_by_region):
        self.world=World(archive)
        self.assignments=assignments_by_region
        require(set(assignments_by_region)<=set(PINS),"unsupported actual assignment region")

    @lru_cache(maxsize=2)
    def source(self,rx,rz):
        key=(rx,rz)
        require(key in self.assignments,"no authenticated region decisions")
        tsv=self.assignments[key]
        require(hashlib.sha256(tsv).hexdigest()==PINS[key],"wrong native assignment source")
        tile,context,plan,streets,buckets,_,_=self.world.region(*key)
        tb=self.world.archive.read(f"{rx}_{rz}/metro.tsv")
        expected=sum(len(v) for v in buckets.values())
        require(verify(BytesTable(tb),BytesTable(tsv))==expected,"missing complete assignment ledger")
        events={r[2]:r for x in tsv.decode().splitlines()[1:] if (r:=x.split("\t"))}
        home={r[2]:k for k,v in buckets.items() for r in v}
        return tile,context,plan,streets,events,home

    def load(self,rx,rz,parcel):
        tile,context,plan,_,rows,home=self.source(rx,rz)
        require(parcel in home,"requested ID does not belong to signed region")
        site=next(v for v in self.world.sites(*home[parcel])["sites"] if v["parcel_id"]==parcel)
        require(not site["support_blocker"],"source site support missing or wet")
        event=rows[parcel]
        era,add=int(event[6]),int(event[11])
        purpose=event[7]
        require(add>0 and int(event[10])<int(event[9]),"no observed demand")
        if purpose=="housing":
            if era<=2:
                form="early_serial_walkup"
            else:
                require(add>=80 and site["street_width_cm"]>=800,"site does not support large later section")
                form="late_sectional_recessed"
            draft,interface=housing(site,event,tile,form)
        elif purpose=="public":
            require(era>=3 and int(event[15])>=500,"premature or unsupported civic assignment")
            form="terrain_pavilion"
            draft=model_public(site,event,tile)
            terrace=draft["decision"]["source_terraces"]
            interface={"public_program":["street-side-vestibule-hall","separate-service-annex"],
                       "floor_plates":[{"polygon_xz_cm":r["footprint_xz_cm"],"floor_y_cm":r["sill_cm"],
                                        "deck_thickness_cm":10} for r in terrace],
                       "connection":{"status":"not physically modeled in this archetype",
                                     "sill_change_cm":abs(terrace[0]["sill_cm"]-terrace[1]["sill_cm"])},
                       "pending":["occupancy-dependent exit count","accessible route","rooms/services"],
                       "rule_edition":"II-L.2-72 official 1973 printing, scope only"}
        else:
            raise ValueError("no historical envelope for this purpose in v1")
        raw_solids=draft["raw_development_collision_solids"]
        ensure_inside_source(site["ordered_corners_xz_cm"],raw_solids)
        check_world_solids(raw_solids)
        out={"schema":SCHEMA,"archive_sha256":ARCHIVE_SHA,"source_planning_context":context,
             "source_assignments_sha256":PINS[(rx,rz)],"source_metro_sha256":plan,
             "source_nature_sha256":tile.sha,"region_xz":[rx,rz],"parcel_id":parcel,
             "source_epoch":era,"assignment_id":event[1],"source_street_id":event[3],
             "actual_raw_capacity_added":add,"actual_unmet_capacity_before":int(event[9])-int(event[10]),
             "archetype":form,"evidence":{k:SOURCE[k] for k in ARCHETYPES[form]},
             "prototype":draft,"interior_handoff":interface,
             "scope":"historical design references, not assigned calendar years, replicated project, real construction, or SNiP compliance",
             "retrofuture_scope":"not generated; experimental source is not evidence of alternate-history technology",
             "playable_accepted":False}
        out["content_sha256"]=digest(b"STRATA/a00-historical-archetype/v1",out)
        return out


def phased_workshop(archive,assignments,carrier_code_sha):
    """Opt-in reconstruction of distinct old/new attached envelope, not retrofuture."""
    from export_dev_east_block import EastBlock
    from export_dev_east_workshop_phases import build as workshop
    actual=workshop(EastBlock(archive,assignments,carrier_code_sha))
    return {"schema":SCHEMA,"scope":"separate DEV retrofit model; not historical time, load calculations, or a wartime facility",
            "shape_rule":"native pending demand plus connected lot network; finite ground bearing and unobstructed old/new portal",
            "phase_geometry":actual,"playable_accepted":False}


def housing(site,event,tile,form):
    late=(form=="late_sectional_recessed")
    a,b,c,d=site["ordered_corners_xz_cm"]
    du,dv=length(a,b),length(a,d)
    require(950<=du<=3400 and 1050<=dv<=3400,"site envelope outside supported housing dimensions")
    g=Builder(site,tile)
    add=int(event[11])
    # Gameplay parameters. Private apartment programs must separately prove the
    # period obligations and usable density. Raw simulation capacity is not occupants.
    eligible_cm2=du*dv*700//1000
    capacity_per_storey=max(6,eligible_cm2//(190000 if late else 135000))
    levels=max(5,min(8,(add+capacity_per_storey-1)//capacity_per_storey)) if late else max(3,min(5,(add+capacity_per_storey-1)//capacity_per_storey))
    base=(25,100,975,880 if late else 940)
    low,high,wet,area=g.exact(g.poly(base))
    require(not wet and area>0 and high-low<=150,"unsupported dry footprint for historical envelope")
    sill=math.ceil(high)+16
    access=road_access(tile,site["road_attachment_xz_cm"],site["entrance_xz_cm"],sill)
    step=285 if late else 280
    deck=20 if late else 16
    core_half=(170000+du-1)//du
    core_depth=(435000+dv-1)//dv
    require(core_half<310 and 100+core_depth<820,"no measured switchback/core reserve")
    core=(500-core_half,100,500+core_half,100+core_depth)
    lift=None
    if late and (levels-1)*step>1400:  # DEV older-height check not verified against finished exterior grade
        lift_width=(180000+du-1)//du
        lift_depth=(215000+dv-1)//dv
        lift=(core[2]+18,120,core[2]+18+lift_width,120+lift_depth)
        require(lift[2]<955,"no measured adjacent lift shaft reserve")
    keep=[core]+([lift] if lift else [])
    panel=("dark-later-panel" if late else "light-serial-concrete")
    glass="recessed-dusty-glazing"
    thicku=(18000+du-1)//du
    thickv=(18000+dv-1)//dv
    bays=max(2,min(7,du//(300 if late else 285)))
    apertures=[]
    plates=[]
    openings=[]
    usable_plate_twice_area=0

    def frontier(plate,y0,y1,floor,side):
        u,v,U,V=plate
        if side=="front":
            boxes=lambda a,b:(a,v,b,v+thickv)
            low,high=u,U
        else:
            boxes=lambda a,b:(a,V-thickv,b,V)
            low,high=u,U
        # Door is centred at the authored entrance in the first floor, not
        # at the middle of whichever symmetrical bay happened to be chosen.
        for i in range(bays):
            p=low+(high-low)*i//bays
            q=low+(high-low)*(i+1)//bays
            x=p+(q-p)//5
            X=q-(q-p)//5
            typ="window"
            lo=y0+(90 if late else 84)
            hi=y0+(225 if late else 212)
            if floor==0 and side=="front" and p<=500<q:
                x,X=max(p+2,500-(61000+du-1)//du),min(q-2,500+(61000+du-1)//du)
                # If the central bay boundary bisects the entrance, merge is
                # not assumed: use an odd count below by construction.
                require((X-x)*du>=105000,"street door too narrow for modeled core")
                typ="entrance"
                lo,hi=y0,y0+218
            g.solid(boxes(p,x),y0,y1,"serial-panel-pier",panel)
            g.solid(boxes(X,q),y0,y1,"serial-panel-pier",panel)
            g.solid(boxes(x,X),y0,lo,"serial-panel-spandrel",panel)
            g.solid(boxes(x,X),hi,y1,"serial-panel-lintel",panel)
            opening=boxes(x,X)
            apertures.append({"floor":floor,"facade":side,"type":typ,"local_rect":opening,
                              "xz_numerator_polygon":g.poly(opening),"y_cm":[lo,hi]})
            if typ=="window":
                z=v+thickv//2 if side=="front" else V-thickv//2
                g.solid((x,z,X,z+2),lo,hi,"inset-window-glazing",glass)
            else:
                openings.append(apertures[-1])

    def deck_tiles(rect,holes):
        u,v,U,V=rect
        xs=sorted({u,U,*[x for a,_,b,_ in holes for x in (a,b)]})
        zs=sorted({v,V,*[z for _,a,_,b in holes for z in (a,b)]})
        for a,b in zip(xs,xs[1:]):
            for c,d in zip(zs,zs[1:]):
                if not any(x<=a<b<=X and z<=c<d<=Z for x,z,X,Z in holes):
                    yield a,c,b,d

    bays=max(3,bays if bays%2 else bays-1)
    prior=base
    for f in range(levels):
        u,v,U,V=base
        # Later silhouette uses unequal returns while all reserved vertical
        # circulation strips remain continuous, and width follows actual lot.
        if late and f>=levels-2:
            bias=(int(g.tile.ground(*framework(site,800,700,False))[0])-
                  int(g.tile.ground(*framework(site,200,700,False))[0]))
            # Retreat only at rear; upper wing remains wholly over prior volume.
            V-=35+(min(65,abs(bias)) if f==levels-1 else 0)
            u+=28 if bias>=0 else 12
            U-=12 if bias>=0 else 28
        plate=(u,v,U,V)
        require(prior[0]<=u<=U<=prior[2] and prior[1]<=v<=V<=prior[3],"unbacked upper setback")
        holes=[] if f==0 else [(l,max(v+thickv,k),r,t) for l,k,r,t in keep]
        require(all(u+thicku<=x<X<=U-thicku and v<z<Z<=V-thickv for x,z,X,Z in holes),
                "core or lift reserve lost through setback")
        y=sill+f*step
        for r in deck_tiles(plate,holes):
            g.solid(r,y-deck,y,"serial-floor-plate",panel)
            usable_plate_twice_area+=area2(g.poly(r))
        if plate!=prior:
            # Top of the now shorter upper plate closes the previous volume
            # with three non-overlapping supported exposed roof strips.
            x,z,X,Z=prior
            for r in ((x,z,u,Z),(U,z,X,Z),(u,V,U,Z)):
                g.solid(r,y-deck,y,"lower-setback-weather-deck","dark-mineral-roof")
        y1=y+step-deck
        frontier(plate,y,y1,f,"front")
        frontier(plate,y,y1,f,"rear")
        for p in ((u,v+thickv,u+thicku,V-thickv),(U-thicku,v+thickv,U,V-thickv)):
            g.solid(p,y,y1,"solid-serial-end-return",panel)
        plates.append({"floor":f,"floor_y_cm":y,"deck_thickness_cm":deck,
                       "clear_to_next_deck_cm":step-deck,"local_lot_uv_per_mille":plate,
                       "polygon_xz_numerator_cm":g.poly(plate),"stair_core_and_lift_opening_local":holes})
        prior=plate
    g.solid(prior,sill+levels*step-deck,sill+levels*step,"independent-roof-slab","dark-mineral-roof")
    for u in (100,475,850):
        for v in (155,460,765):
            r=(u,v,u+50,v+50)
            lo,hi,wet,p_area=g.exact(g.poly(r))
            require(not wet and p_area>0 and hi<=sill-deck+4,"pier lacks supporting native ground")
            # 16cm set-up for early deck; 20cm late deck needs 4cm footing embed.
            require(hi<=sill-deck,"pier intrudes into authentic terrain at slab soffit")
            g.solid(r,math.floor(lo)-4,sill-deck,"source-ground-bearing-pier","rough-cast-plinth")
    gap=levels*step
    draft={"positions_xzy_cm":g.vertices,"triangles_with_material":g.faces,"raw_development_collision_solids":g.solids,
           "draw_double_sided":True,"levels":levels,"height_cm":gap,"sill_cm":sill,
           "documented_source_relief_cm":str(high-low),"source_access_observation":access,
           "actual_deck_area_to_authored_lot_area":str(Fraction(usable_plate_twice_area,
                                                               area2(g.poly((0,0,1000,1000))))),
           "design_envelope_only":True}
    edition="II-L.1-71* 1978 printing" if late else "II-L.1-62 1963 approval"
    interface={"rule_edition":edition,"footprint_lot_width_depth_cm":[du,dv],"signed_xz_denominator":DEN,
               "floor_plates":plates,"actual_facade_apertures":apertures,"actual_entry":openings,
               "stairs":{"status":"clear core reservation, not stair geometry",
                         "outer_core_local_lot_uv_per_mille":core,"primary_flight_clear_width_requirement_cm":105},
               "lift":{"status":"shaft reservation, not lift design","local_lot_uv_per_mille":lift},
               "pending":["kitchen room metrics and daylight","furnished layouts","stair runs and egress",
                          "review editions, grades and lift regime","structure and weather enclosure"]}
    return draft,interface


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("rx",type=int)
    p.add_argument("rz",type=int)
    p.add_argument("parcel",help="source ID, or 'phase' for modeled eastern workshop phases")
    a=p.parse_args()
    archive=a.archive.read_bytes()
    assignment=a.assignments.read_bytes()
    if a.parcel=="phase":
        from export_dev_terrain_c1 import producer_hash
        require((a.rx,a.rz)==(0,0),"modeled retrofit source is east only")
        value=phased_workshop(archive,assignment,producer_hash(Path(__file__).parent))
    else:
        src=SourceWorld(archive,{(a.rx,a.rz):assignment})
        value=src.load(a.rx,a.rz,a.parcel)
    print(canonical(value).decode())
