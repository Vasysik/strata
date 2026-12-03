"""ED1: DEV-only, source-bound construction biographies; no world/runtime writes."""
import argparse
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from export_dev_east_block import EastBlock, ASSIGNMENT_SHA
from export_dev_east_workshop_phases import build as east_phases
from export_dev_historical_archetypes import SourceWorld
from export_dev_exteriors import canonical, digest
from export_dev_terrain_c1 import producer_hash
from verify_seam_approaches import require

HOST = "08e1e087f1291b219f19a4ab8bb5a46c565dd1c0014b2685f3ce39ffa4447179"
HOUSE = "99c30bc147afd069baf9d02b769833f6acc78593fc184a30441ef86c9b1f74fa"
PH = "12a2d9f1c8316f065092c360a43287b221ccfaf16836580eaff2fce0222f7f64"
HH = "655f865456162b8beda81e2a68aeff43ea37a0e9f2d9562a630fb6ebaf642915"
PLANS = ("continue", "freeze-annex", "retire", "reuse-host", "clear-lot")
RULE = "STRATA_ED1_EXPLICIT_SCENARIO"
# Ordinals below express dependency, not years/durations. Slots in one epoch
# interleave independent sites for replay, not an observed order of events.
def bind(raw, assignments):
    source_dir = Path(__import__("export_dev_terrain_c1").__file__).resolve().parent
    b = EastBlock(raw, assignments, producer_hash(source_dir))
    v = east_phases(b)["selected"]
    h = SourceWorld(raw, {(0,0):assignments}).load(0,0,HOUSE)
    g = v["reported_evidence"]
    require(v["parcel_id"] == HOST and v["content_sha256"] == PH and h["content_sha256"] == HH, "not authenticated silhouettes")
    require(g["nearby_native_receipts"]["housing"]["parcel_id"] == HOUSE, "neighbor not linked")
    ledger = b.world.archive.read("0_0/metro.tsv")
    rows = [s.split("\t") for s in ledger.decode().splitlines()]
    e = {int(r[2]):r for r in rows if r[:2] == ["E","0"]}
    f = {int(r[2]):r for r in rows if r[:2] == ["F","0"]}
    lots = {r[2]:r for r in rows if r[:2] == ["L","0"]}
    def cite(r):
        return {"row":r, "line_sha256":sha256(("\t".join(r)+"\n").encode()).hexdigest()}
    return dict(raw=sha256(raw).hexdigest(), metro=sha256(ledger).hexdigest(), v=v, h=h, e=e, f=f, lots=lots,
                refs={p:{"A":cite(b.events[p]),"L":cite(lots[p])} for p in (HOST,HOUSE)},
                context=b.meta["planning_context"], cite=cite)

def produce(src, plan):
    require(plan in PLANS, "choose an explicit ED1 scenario")
    v,h = src["v"],src["h"]
    a,b = v["stages"]
    g = v["reported_evidence"]
    birth, expand = g["host_source_epoch"],g["later_observed_epoch"]
    require(expand > birth and expand == h["source_epoch"] and g["unmet_at_start"]>0,
            "no later linked demand; extension not admitted")
    components = {}
    def register(rows):
        ids = set()
        for r in rows:
            k = digest(b"STRATA/ED1/solid",r)
            require(k not in ids, "duplicate source solid")
            ids.add(k)
            components[k] = r
        return ids
    old, new = (register(s["geometry"]["raw_development_collision_solids"]) for s in (a,b))
    house = register(h["prototype"]["raw_development_collision_solids"])
    def part(ids, fn):
        return {k for k in ids if fn(components[k]["role"])}
    def by(ids, suffix):
        return part(ids,lambda r:r.endswith(suffix))
    add = part(new, lambda r:r.startswith("stage-two-"))
    require(old-new and add and new-add-old, "exact portal replacement missing")
    piers,slab = by(old,"bearing-pier"),by(old,"bearing-floor-slab")
    roof = part(old,lambda r:"roof" in r)
    foundations, base, wing_roof = by(add,"bearing-pier"),by(add,"bearing-floor-slab"),by(add,"-roof")
    hpiers = by(house,"ground-bearing-pier")
    roofh = by(house,"independent-roof-slab")
    glazing = by(house,"window-glazing")
    effects, last, last_ids, last_stamp = [],{}, {}, {}
    footprints={p:[[int(v) for v in x.split(",")] for x in src["lots"][p][7].split(";")] for p in (HOST,HOUSE)}
    def event(p, ep, slot, kind, ids, access, use, fence, trigger):
        require((ep,slot)>last_stamp.get(p,(-1,-1)), "non-monotone local history")
        prev = last_ids.get(p,set())
        eid=digest(b"STRATA/ED1/event",[src["context"],p,ep,slot,kind,sorted(ids),access,use,fence,last.get(p),trigger])
        effects.append(dict(parcel=p,clock=[ep,slot],id=eid,previous=last.get(p),kind=kind,
                            trigger=trigger,add=sorted(ids-prev),remove=sorted(prev-ids),solids=len(ids),
                            solid_set_sha256=digest(b"STRATA/ED1/set",sorted(ids)),gate_policy=access,
                            modeled_use=use,source_use=src["lots"][p][5],
                            closed_fence_xz_cm=(footprints[p] if fence else None),
                            produced_route=False,source_capacity_delta=0))
        last[p]=eid;last_ids[p]=set(ids);last_stamp[p]=(ep,slot)
    cause=src["refs"][HOST]["A"]["line_sha256"]
    hc=src["refs"][HOUSE]["A"]["line_sha256"]
    extension=[g["nearby_native_receipts"][u]["event_id"] for u in ("housing","workshop")]
    def H(e,s,n,ids,acc,use,reason,close=False):
        event(HOST,e,s,n,ids,acc,use,close,reason)
    for slot,n,ids in [(1,"host-lot-reserved",set()),(3,"host-ground-bearings",piers),
                       (5,"host-slab",piers|slab),(9,"host-enclosure",old-roof),
                       (13,"host-roof-and-monitor",old)]:
        H(birth,slot,n,ids,"worksite-only",None,["assigned-workshop",cause])
    H(birth,15,"host-released",old,"front-only","workshop",["modeled-commission",cause])
    H(expand,1,"rear-yard-reserved",old,"front-only","workshop",["linked-later-pressure",*extension])
    H(expand,4,"annex-ground-bearings",old|foundations,"front-only","workshop",extension)
    H(expand,7,"annex-slab",old|foundations|base,"front-only","workshop",extension)
    if plan=="freeze-annex":
        H(expand,10,"annex-stopped-at-slab",old|foundations|base,"front-only","workshop",
          ["explicit-scenario:withhold-wing-completion",*extension])
    else:
        H(expand,10,"annex-walls",old|(add-wing_roof),"front-only","workshop",extension)
        H(expand,13,"annex-weather-tight-host-still-sealed",old|add,"front-only","workshop",extension)
        H(expand,16,"internal-opening-formed",new,"internal-worksite-only","workshop",extension)
        H(expand,19,"annex-connected",new,"front-and-annex","workshop",extension)
    # This later neighbor really belongs to the qualifying A04 demand pair.
    # Replay physical decks, not eight generic epoch labels. Each envelope slice
    # stops at the underside of the next native deck; no interior access proof.
    levels=h["interior_handoff"]["floor_plates"]
    event(HOUSE,expand,2,"housing-released-to-build",set(),"no-entry",None,False,[hc])
    event(HOUSE,expand,5,"housing-ground-bearings",hpiers,"worksite-only",None,False,[hc])
    for i,lev in enumerate(levels):
        limit=(levels[i+1]["floor_y_cm"]-levels[i+1]["deck_thickness_cm"] if i+1<len(levels)
               else min(components[k]["y_range_cm"][0] for k in roofh))
        ids=hpiers|{k for k in house-glazing-roofh if components[k]["y_range_cm"][1]<=limit}
        event(HOUSE,expand,8+i*2,"housing-storey-"+str(i+1),ids,"worksite-only",None,False,[hc])
    event(HOUSE,expand,24,"housing-roofed",house-glazing,"worksite-only",None,False,[hc])
    event(HOUSE,expand,26,"housing-envelope-fitted",house,"interior-unverified","housing-envelope",False,[hc])
    # Explicitly opt-in local disposition needs a change in real district signals.
    # Deterioration of a specific hall is not encoded by either E or F.
    retire=next((i for i in sorted(src["e"]) if i>expand and i-1 in src["e"] and
                 int(src["e"][i][8])==0<int(src["e"][i-1][8]) and
                 int(src["e"][i][5])<int(src["e"][i-1][5])),None)
    if plan in ("retire","reuse-host","clear-lot"):
        require(retire is not None, "no depletion plus falling modeled extraction jobs")
        r=["district-context-not-a-parcel-closure",src["cite"](src["e"][retire-1])["line_sha256"],
           src["cite"](src["e"][retire])["line_sha256"],"explicit-policy:"+plan]
        H(retire,1,"workshop-stood-down",new,"no-entry",None,r)
        H(retire,3,"workshop-abandoned-in-scenario",new,"no-entry",None,r)
        H(retire,5,"site-fenced",new,"closed-perimeter",None,r,True)
        if plan!="retire":
            H(retire,7,"host-rear-closed-before-wing-removal",old|add,"closed-perimeter",None,r,True)
            H(retire,9,"wing-roof-removed",old|(add-wing_roof),"closed-perimeter",None,r,True)
            H(retire,11,"wing-stripped-to-slab",old|foundations|base,"closed-perimeter",None,r,True)
            H(retire,13,"original-host-retained",old,"closed-perimeter",None,r,True)
            if plan=="reuse-host":
                H(retire,15,"host-earmarked-for-storage",old,"closed-perimeter","storage-proposal",r,True)
                H(retire,17,"host-reused-for-storage",old,"authorized-front-only","storage-scenario",r)
            else:
                H(retire,15,"host-stripped-to-shell",old-roof,"closed-perimeter",None,r,True)
                H(retire,17,"host-stripped-to-slab",piers|slab,"closed-perimeter",None,r,True)
                H(retire,19,"lot-cleared-boundary-retained",set(),"closed-perimeter",None,r,True)
    cite=src["cite"]
    events=sorted(effects,key=lambda x:(x["clock"],x["parcel"]))
    return {"schema":RULE,"policy":plan,"archive_sha256":src["raw"],"assignments_sha256":ASSIGNMENT_SHA,
            "metro_sha256":src["metro"],"context":src["context"],"region":[0,0],"district":0,
            "calendar_mapping":None,"source_frame_count":len(src["f"]),"source":src["refs"],
            "district_frames":[cite(x) for _,x in sorted(src["f"].items())],
            "district_economy":[cite(x) for _,x in sorted(src["e"].items())],
            "original_lot_boundaries_xz_cm":footprints,
            "phase_design_sha256":PH,"housing_design_sha256":HH,"linked_later_demand":g,
            "annex_area_cm2":str(Fraction(b["additional_floor_area_cm2"])),
            "components":components,"events":events,"terminal_by_parcel":last,
            "scope":"Counterfactual ED1 DEV state deltas on existing source-bound solids, not native A04 events, actual residents, calendar history, construction instructions, routed access, working fences, final art or playable build. No rebalance of source capacities. Holding unfinished is only for the modeled horizon; nothing proves it would never be completed. With no further source/policy each site holds its last modeled state; ultimate fate unknown."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path);p.add_argument("assignments",type=Path)
    p.add_argument("--scenario",required=True,choices=PLANS)
    a=p.parse_args()
    print(canonical(produce(bind(a.archive.read_bytes(),a.assignments.read_bytes()),a.scenario)).decode())

if __name__=="__main__":
    main()
