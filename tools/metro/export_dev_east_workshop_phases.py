"""Versioned connected workshop + later maintenance annex on genuine east soil.

The assignment ledger is observed. Construction phasing and program are explicit
noncanonical design alternatives, not A04 historical events or extra capacity.
"""
import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import heapq
import math
from pathlib import Path

from export_dev_causal_block import ensure_inside_source
from export_dev_civic_access import verify_headroom
from export_dev_east_block import EastBlock
from export_dev_exteriors import canonical, check_world_solids, digest, length, positive_overlap
from export_dev_heavy_ensemble import Builder, DEN, framework
from export_dev_terrain_c1 import producer_hash
from verify_seam_approaches import parse, require
from verify_seam_profile import coords

SCHEMA="STRATA_A00_EAST_WORKSHOP_PHASES_DEV1"


def source_pressures(block):
    _,_,_,streets,_,_,_=block.world.region(0,0)
    frames={int(r[2]):r for r in parse(block.world.archive.read("0_0/metro.tsv"))[-1]["F"] if r[1]=="0"}
    network=defaultdict(list)
    for street in streets.values():
        if street[1]!="0":
            continue
        a,b=map(coords,street[5].split(";"))
        weight=length(a,b)
        network[a].append((weight,b))
        network[b].append((weight,a))
    late=[r for r in block.events.values() if r[5]=="0" and r[7] in ("workshop","housing")]
    groups=defaultdict(list)
    for r in late:
        groups[(int(r[6]),r[7])].append(r)
    return streets,frames,network,groups


def network_distance(network,streets,street_id):
    starts=list(map(coords,streets[street_id][5].split(";")))
    # Weight from the attachment midpoint to both known junctions. Existing
    # #47 legs are 25m or 25√2m; all distances reported as integer cm.
    start_c=length(*starts)//2
    d={p:start_c for p in starts}
    q=[(start_c,p) for p in starts]
    heapq.heapify(q)
    while q:
        cost,p=heapq.heappop(q)
        if d[p]!=cost:
            continue
        for weight,v in network[p]:
            if v in d and d[v]<=cost+weight:
                continue
            d[v]=cost+weight
            heapq.heappush(q,(d[v],v))
    return d


def evidence(event,streets,frames,network,groups):
    born=int(event[6])
    distance=network_distance(network,streets,event[3])
    for phase in sorted(frames):
        prior=frames.get(phase-1)
        if phase<=born or not prior:
            continue
        cap=int(prior[6])  # F frame's previous aggregate workshop capacity
        target=int(frames[phase][3])//8
        if target<=cap:
            continue
        near={}
        for purpose in ("workshop","housing"):
            candidates=[]
            for later in groups.get((phase,purpose),()):
                a,b=map(coords,streets[later[3]][5].split(";"))
                provisional=min(distance.get(a,10**12),distance.get(b,10**12))+length(a,b)//2
                if provisional<=30000:
                    candidates.append((provisional,later[2],later[1],int(later[9]),int(later[10]),int(later[11])))
            if candidates:
                near[purpose]=min(candidates)
        if set(near)=={"workshop","housing"}:
            return {"host_assignment_id":event[1],"host_source_epoch":born,
                    "later_observed_epoch":phase,"workshop_target":target,
                    "prior_workshop_capacity":cap,"unmet_at_start":target-cap,
                    "nearby_native_receipts":{u:dict(zip(("network_distance_cm","parcel_id","event_id",
                                                        "target","before","added"),r))
                                              for u,r in sorted(near.items())}}
    raise ValueError("no connected later unmet workshop and residential context")


def hull_stage(site,tile,host_width,du,dv,phase,with_annex,base_sill,street,other_lots,other_streets):
    # Reservation depth derives from required area. Host frontage remains aligned
    # with the authentic lot. Rear attachment is a narrower on-grade workshop hall.
    g=Builder(site,tile)
    rear=618
    az=min(976,rear+(phase["nominal_annex_program_cm2"]*1000000+host_width*du*dv-1)//(host_width*du*dv))
    annex=(500-host_width//2,rear,500+host_width//2,az)
    host=(40,80,960,rear)
    h_low,h_high,h_wet,h_area=g.exact(g.poly(host))
    a_low,a_high,a_wet,a_area=g.exact(g.poly(annex))
    require(not h_wet and not a_wet and h_area>0 and a_area>0,"wet or unsupported variant footprint")
    require(a_area/2>=phase["nominal_annex_program_cm2"],"demand area cannot fit reserved supported rear footprint")
    sill=base_sill
    require(sill>=math.ceil(max(h_high,a_high) if with_annex else h_high)+10,
            "retrofit would raise existing host threshold")
    require(sill-min(h_low,a_low if with_annex else h_low)<=170,"excessive foundation span")
    opening=(420,580)
    require((opening[1]-opening[0])*du>=240000,"workshop door too narrow")
    require(annex[0]+35<opening[0] and opening[1]<annex[2]-35 and rear+50<az,
            "no space for clearance inside new wing")

    def skin(r,front,reardoor,top,stage):
        a,b,c,d=r
        wu=(18000+du-1)//du
        wv=(18000+dv-1)//dv
        column="original-weathered-panel" if stage==0 else "later-cast-concrete-with-seams"
        roof="original-bituminous-roof" if stage==0 else "later-corrugated-annex-roof"
        scope="stage-one" if stage==0 else "stage-two"
        def solid(r,y0,y1,role,mat):
            g.solid(r,y0,y1,scope+"-"+role,mat)
        solid(r,sill-10,sill,"bearing-floor-slab",column)
        solid(r,top,top+12,"roof",roof)
        def end(z0,z1,door,role):
            if door:
                l,h=opening
                solid((a,z0,l,z1),sill,top,role,column)
                solid((h,z0,c,z1),sill,top,role,column)
                solid((l,z0,h,z1),sill+275,top,"door-lintel",column)
            else:
                solid((a,z0,c,z1),sill,top,role,column)
        if front!="shared":
            end(b,b+wv,front,"front-wall")
        if reardoor!="shared":
            end(d-wv,d,reardoor,"rear-wall")
        solid((a,b+wv,a+wu,d-wv),sill,top,"left-wall",column)
        solid((c-wu,b+wv,c,d-wv),sill,top,"right-wall",column)
        if front=="shared":  # close the tips of the annex side walls at the seam; no second wall over host's wall.
            solid((a,b,a+wu,b+wv),sill,top,"left-interface-seam",column)
            solid((c-wu,b,c,b+wv),sill,top,"right-interface-seam",column)
        # Paired bearing rows plus intermediate interior piers under each slab.
        # All piers terminate at surveyed ground; never infer material strength.
        center_u=(a+c)//2-21
        center_v=(b+d)//2-22
        for u in (a+28,center_u,c-71):
            for v in (b+28,center_v,d-72):
                post=(u,v,u+43,v+44)
                low,high,wet,area=g.exact(g.poly(post))
                require(not wet and area>0 and high<=sill-10,"pier cannot meet untouched ground")
                solid(post,math.floor(low)-3,sill-10,"bearing-pier",column)

    skin(host,True,with_annex,sill+520,0)
    # Retain the taller original monitor silhouette above the host hall.
    for r in ((300,235,700,247),(300,383,700,395),(300,247,313,383),(687,247,700,383)):
        g.solid(r,sill+532,sill+627,"stage-one-roof-monitor-wall","original-monitor-aged-glass")
    g.solid((300,235,700,395),sill+627,sill+637,"stage-one-roof-monitor","original-bituminous-roof")
    treads=g.front_apron(sill,street,other_lots)
    for tread in (s for s in g.solids if s["role"]=="frontage-bearing-tread"):
        require(not any(positive_overlap(tread["corners_xz_numerator_cm"],street_plan(r))
                        for r in other_streets),"frontage apron obstructs another source street")
    start=80
    stop=az-65 if with_annex else rear-45
    g.clear((440,start,560,stop),sill,"continuous-clear-workshop-route")
    if with_annex:
        skin(annex,"shared",False,sill+335,1)
    verify_headroom(g.paths,g.solids)
    check_world_solids(g.solids)
    ensure_inside_source(site["ordered_corners_xz_cm"],
                         [s for s in g.solids if s["role"]!="frontage-bearing-tread"])
    waypoints=[*g.road_waypoints]
    for v,label in ((start,"main-entry-threshold"),(320,"host-hall"),
                    *(([(rear-16,"original-rear-portal"),(rear+24,"annex-threshold"),(stop,"annex-work-room")]
                       if with_annex else []))):
        waypoints.append([*framework(site,500,v),sill,label])
    return {"geometry":{"positions_xzy_cm":g.vertices,"triangles_with_material":g.faces,
                        "raw_development_collision_solids":g.solids,"draw_double_sided":True},
            "source_sill_cm":sill,"source_host_floor_area_cm2":str(h_area/2),
            "additional_floor_area_cm2":str(a_area/2) if with_annex else "0",
            "verified_walk_witness_xz_numerator_y_cm":waypoints,
            "frontage_stair_treads":treads,"no_cut_or_fill":True,
            "internal_clear_width_cm":du*120//1000,"passage_a07_admitted":False}


def street_plan(row):
    a,b=map(coords,row[5].split(";"))
    ax,az=a
    bx,bz=b
    dx,dz=bx-ax,bz-az
    # Project using integer floor length as a conservative outer half-width.
    width=int(row[4])
    size=2*length(a,b)
    i,j=Fraction(-dz*width*DEN,size),Fraction(dx*width*DEN,size)
    return [(DEN*x+s*i,DEN*z+s*j) for (x,z),s in ((a,-1),(b,-1),(b,1),(a,1))]


def model(block,parcel,context):
    streets,frames,network,groups=context
    event=block.events[parcel]
    site=block.sites[parcel]
    require(site["organic_purpose"]=="workshop","only source workshop hosts the workshop annex")
    prior=block.load(parcel)
    du=length(*site["ordered_corners_xz_cm"][:2])
    dv=length(site["ordered_corners_xz_cm"][0],site["ordered_corners_xz_cm"][3])
    require(min(du,dv)>=1600,"small lot cannot support attached circulation")
    proof=evidence(event,*context)
    proof["nominal_annex_program_cm2"]=min(proof["unmet_at_start"],int(event[11]))*18000
    g=Builder(site,block.tile)
    _,high,_,_=g.exact(g.poly((40,80,960,618)))
    road=[x*DEN for x in site["road_attachment_xz_cm"]]
    destination=framework(site,500,80)
    axis=tuple(y-x for x,y in zip(road,destination))
    run=math.isqrt(sum(x*x for x in axis))//DEN
    require(run>int(event[15])//2+5,"no frontage outside source road")
    first=(1000*(int(event[15])//2+5)+run-1)//run
    toe,_=block.tile.ground(*(Fraction(x+d*first//1000,DEN) for x,d in zip(road,axis)))
    # Both modeled phases share this datum before the addition is considered.
    # On this actual downhill front, the road edge sets the walk-in floor.
    sill=max(math.ceil(high)+10, math.ceil(toe)+10)
    others=[]
    for group in block.world.region(0,0)[4].values():
        for r in group:
            if r[2]!=parcel:
                others.append([(DEN*x,DEN*z) for x,z in map(coords,r[7].split(";"))])
    near_streets=[r for k,r in streets.items() if k!=event[3]
                  and int(r[1])==int(event[5])]
    results=[]
    for stage in (False,True):
        result=hull_stage(site,block.tile,770,du,dv,proof,stage,sill,streets[event[3]],others,near_streets)
        result["modeled_at_observed_epoch"]=proof["later_observed_epoch"] if stage else int(event[6])
        result["source_phase_name"]="annex_with_cut_rear_portal" if stage else "original_hall_with_closed_rear"
        results.append(result)
    result={"schema":SCHEMA,"source_region_xz":(0,0),"source_tile_sha256":block.tile.sha,
            "parcel_id":parcel,"street_id":event[3],"planning_context":block.meta["planning_context"],
            "assignment_sha256":block.meta["assignments_sha256"],
            "previous_east_comparison_raw_sha256":hashlib.sha256(canonical(prior)).hexdigest(),
            "reported_evidence":proof,"stages":results,
            "scope":"modeled alternate morphology; no original construction/renovation event, additional booked jobs or proven door-to-home route"}
    result["content_sha256"]=digest(b"STRATA/a00-east-workshop-phase-dev1",result)
    return result


def build(block):
    context=source_pressures(block)
    found=[]
    rejected={}
    for p in block.meta["indexed_parcels"]:
        if block.sites[p]["organic_purpose"]!="workshop":
            continue
        try:
            result=model(block,p,context)
        except ValueError as exc:
            rejected[p]=str(exc)
        else:
            receipts=result["reported_evidence"]["nearby_native_receipts"]
            found.append((sum(r["network_distance_cm"] for r in receipts.values()),p,result))
    require(found,"no authentic east attachment passes; "+str(rejected))
    _,_,result=min(found,key=lambda x:x[:2])
    return {"selected":result,"supported_hosts":len(found),"rejected_workshop_hosts":rejected}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("assignments",type=Path)
    a=parser.parse_args()
    east=EastBlock(a.archive.read_bytes(),a.assignments.read_bytes(),producer_hash(Path(__file__).parent))
    print(canonical(build(east)).decode())
