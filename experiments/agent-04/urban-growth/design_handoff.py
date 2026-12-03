#!/usr/bin/env python3
"""Enrich exact historical construction records. No new genesis or terrain edits."""
import csv, hashlib, io, json, sys, zipfile
from collections import Counter
from pathlib import Path
CITY_SHA="94f0f42761ae6a3e0b3b259f5785c41c80789dd6f20210d68532fe1655dc994c"
CITY_ZIP="43bf8d02e023dd7c287368e219fc64df4343b29060735df3983ae41acd9a2a77"
SUPPORT_ZIP="ec820a1597d852de4be6ca26aa376c034f0cc35a7aab00d49cf2ea2d443f17d2"
A05="30b7557e287988408071870514564a3f9a379524"
ENGINEERING_ZIP="6a0f9291f1babb51ba261fddef2102ea57dfa21f6239303a6936e44e31bab427"
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def dump(p,d):p.write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")
def read_inputs(city,support):
    require(sha(city.read_bytes())==CITY_ZIP,"city archive mismatch")
    require(sha(support.read_bytes())==SUPPORT_ZIP,"A03 archive mismatch")
    with zipfile.ZipFile(city) as c,zipfile.ZipFile(support) as s:
        for line in c.read("SHA256SUMS").decode().splitlines():
            h,p=line.split(maxsplit=1);require(sha(c.read(p.removeprefix("./")))==h,"city hash mismatch "+p)
        data=c.read("city.json")
        require(sha(data)==CITY_SHA and data==s.read("city-support/city.json"),"A03 city mismatch")
        receipt=json.loads(s.read("city-support/terrain-receipt.json"))
        require(receipt["city_sha256"]==CITY_SHA and receipt["lot_snapshots"]==273,"A03 receipt mismatch")
        rows=list(csv.DictReader(io.StringIO(s.read("city-support/lots.csv").decode())))
        require(len(rows)==273,"A03 coverage")
        return json.loads(data),{(int(r["epoch"]),int(r["town"]),r["parcel"]):r for r in rows},receipt
def footprint_rect(s, margin):
    a,b=s["a_cm"],s["b_cm"]
    return [min(a[0],b[0])-margin,min(a[1],b[1])-margin,max(a[0],b[0])+margin,max(a[1],b[1])+margin]
def intersects(a,b,rect):
    x0,z0,x1,z1=rect
    return max(min(a[0],b[0]),x0)<=min(max(a[0],b[0]),x1) and max(min(a[1],b[1]),z0)<=min(max(a[1],b[1]),z1)
def rail_plan(d):
    road=[s for t in d["frames"][-1]["towns"] for s in t["streets"]]
    rail=d["rail_cm"]
    # Preserve the existing interregional route; replace urban terminal tails
    # by transfer nodes on existing trunk, never invent a raised rail deck.
    # 8m road width + provisional 8m rail reservation -> 8m centerline clearance.
    margin=800
    flags=[]
    for s in road:
        if not s["rail_intersection"]:continue
        rel=set()
        a,b=s["a_cm"],s["b_cm"]
        for c,e in zip(rail,rail[1:]):
            if not intersects(c,e,footprint_rect(s,0)):continue
            same_axis=(a[0]==b[0])==(c[0]==e[0])
            axis=1 if a[0]==b[0] else 0
            overlap=min(max(a[axis],b[axis]),max(c[axis],e[axis]))-max(min(a[axis],b[axis]),min(c[axis],e[axis]))
            rel.add("longitudinal-overlap" if same_axis and overlap>0 else "point-contact")
        flags.append({"street":s["id"],"original_relation":sorted(rel)})
    require(len(flags)==19,"unexpected flags")
    def conflicts(i,j):
        return [s["id"] for s in road if any(intersects(a,b,footprint_rect(s,margin)) for a,b in zip(rail[i:j],rail[i+1:j+1]))]
    trunk=d["trunk_cm"]
    # Require exact source trunk vertices as terminal transfer nodes.
    options=[]
    for i in range(len(rail)-1):
        for j in range(i+1,len(rail)):
            if rail[i] not in trunk or rail[j] not in trunk:continue
            if conflicts(i,j):continue
            # Keep both ends near their original settlement; maximize retained route.
            options.append((i+len(rail)-1-j,i,j))
    require(options,"no safe terminal truncation")
    _,i,j=min(options)
    retained=rail[i:j+1]
    require(not conflicts(i,j),"retained rail intersects local streets")
    return {"status":"proposed-terminal-transfer-not-engineered","original_flagged_streets":flags,
        "retained_rail_cm":retained,"retired_west_tail_cm":rail[:i+1],"retired_east_tail_cm":rail[j:],
        "west_transfer_trunk_cm":trunk[:trunk.index(rail[i])+1],"east_transfer_trunk_cm":trunk[trunk.index(rail[j]):],
        "centerline_clearance_cm":margin,"remaining_local_street_corridor_conflicts":0,
        "physical_crossing_acceptance":False,"mainline_trunk_coincidence_unresolved":True}
def prepare(city,support,engineering,out):
    d,rows,receipt=read_inputs(city,support)
    out.mkdir(parents=True,exist_ok=True)
    require(sha(engineering.read_bytes())==ENGINEERING_ZIP,"engineering archive mismatch")
    with zipfile.ZipFile(engineering) as ez:
        sums=json.loads(ez.read("SHA256SUMS.json"))
        require(len(sums)==4,"engineering inventory")
        for p,h in sums.items():
            require(sha(ez.read(p))==h,"engineering hash mismatch "+p)
            (out/p).write_bytes(ez.read(p))
        eng=json.loads(ez.read("engineering.json"))
    require(eng["source_city_sha256"]==CITY_SHA and eng["source_world"]==d["source_world"],"engineering source mismatch")
    eng_lots={l["parcel"]:l for l in eng["lots"]}
    eng_roads={r["id"]:r for r in eng["roads"]}
    require(len(eng_lots)==63 and len(eng_roads)==50,"engineering coverage")
    events={e["id"]:e for e in d["events"]}
    requests={}
    attachments=0
    for f in d["frames"]:
        for t in f["towns"]:
            roads={s["id"]:s for s in t["streets"]}
            original_by_road={s["id"]:{tuple(p) for p in s["path_cm"]} for s in t["streets"]}
            for l in t["lots"]:
                r=rows[f["epoch"],t["town"],l["id"]]
                require(r["building"]==l["building"] and r["event"]==l["event"] and r["street"]==l["street"] and int(r["error_cm"])==0,"A03 row mismatch")
                road=roads[l["street"]]
                p=l["approach_cm"][0]
                a,b=road["a_cm"],road["b_cm"]
                require(intersects([p[0],p[2]],[p[0],p[2]],footprint_rect(road,0)),"attachment not on street")
                if p not in road["path_cm"]:
                    road["path_cm"].append(p)
                road["path_cm"].sort(key=lambda q:(q[0],q[2]))
                require(p in road["path_cm"],"missing exact attachment")
                attachments+=1
                er=eng_lots[l["id"]]
                require(er["footprint_cm"]==l["footprint_cm"] and er["approach_cm"]==l["approach_cm"] and er["street"]==l["street"],"engineering footprint/approach mismatch")
                require(p in eng_roads[l["street"]]["points_cm"],"attachment not in A03 engineering output")
                lo,hi=er["grade_min_cm"],er["grade_max_cm"]
                require(hi-lo<=200 and lo<=int(r["min_surface_cm"])<=int(r["max_surface_cm"])<=hi and int(r["entrance_y_cm"])==l["entrance_cm"][1],"grade mismatch")
                built=[e for e in events.values() if e["subject"]==l["building"] and e["epoch"]==l["building_epoch"] and e["kind"] in ("construction","replacement")]
                require(len(built)==1,"missing construction")
                e=built[0]
                l["construction"]=e["id"]
                l["state_event"]=l["event"]
                l["construction_epoch"]=l["building_epoch"]
                l["grade_min_cm"]=lo;l["grade_max_cm"]=hi
                l["terrain_source_hashes"]=er["source_tile_hashes"]
                l["natural_anchor_cm"]=er["natural_anchor_cm"]
                l["road_attachment_vertex"]=er["road_attachment_vertex"]
                l["support_geometry_index"]=er["support_geometry_index"]
                l["setback_probe_cm"]=er["setback_probe_cm"]
                l["road_attachment_cm"]=p
                l["parcel_boundary_entrance_cm"]=l["entrance_cm"]
                l["foundation_floor_request_cm"]=max(hi,l["entrance_cm"][1])
                l["threshold_transition_status"]="A03/A05 physical validation required"
                if l["building"] not in requests:
                    require(f["epoch"]==e["epoch"],"construction frame missing")
                    predecessor=next((events[x] for x in e["predecessors"] if events[x]["kind"] in ("construction","replacement")),None)
                    lineage=predecessor["id"] if predecessor else e["id"]
                    m=t["metrics"]
                    town_source=d["towns"][t["town"]]
                    prev=d["frames"][f["epoch"]-1]["towns"][t["town"]]["metrics"]
                    requests[l["building"]]={"natural_anchor_cm":er["natural_anchor_cm"],"engineering_sha256":sums["engineering.json"],"building":l["building"],"parcel":l["id"],"event":e["id"],"epoch":e["epoch"],"kind":e["kind"],"lineage":lineage,"predecessors":e["predecessors"],"use":l["use"],"housing_resident_places":l["housing"],"jobs":l["jobs"],"demand":{"town_target_population":m["target_population"],"previous_population":prev["population"],"previous_housing":prev["housing"],"epoch_population":m["population"],"epoch_housing":m["housing"],"epoch_workshop_jobs":m["workshop_jobs"],"epoch_unmet_housing":m["unmet_housing"],"epoch_unmet_workshop_jobs":m["unmet_workshop_jobs"],"source_catchment":town_source["reachable_eligible_cells"]},"resources":{"local_ore_remaining":m["ore_remaining"],"mined":m["mined"],"construction_supply":"provisional market-access assumption, no material stock ledger in predecessor model","trunk_available":e["epoch"]>=2,"rail_available":e["epoch"]>=3},"footprint_cm":l["footprint_cm"],"entrance_cm":l["entrance_cm"],"grade_min_cm":lo,"grade_max_cm":hi,"floor_request_cm":l["foundation_floor_request_cm"],"terrain_source_hashes":l["terrain_source_hashes"]}
            for s in t["streets"]:
                points=s["path_cm"]
                for a,b in zip(points,points[1:]):
                    run=abs(a[0]-b[0])+abs(a[2]-b[2])
                    require(0<run<=1000 and abs(a[1]-b[1])*1000<=120*run,"attachment slope")
                require(original_by_road[s["id"]] <= {tuple(p) for p in points},"source points changed")
    require(attachments==273 and len(requests)==66,"coverage")
    lines=[]
    for k,q in sorted(requests.items()):
        lines.append("\t".join(map(str,[k,q["lineage"],q["epoch"],q["use"],q["housing_resident_places"],q["jobs"],*q["footprint_cm"],*q["entrance_cm"],q["grade_min_cm"],q["floor_request_cm"],q["grade_max_cm"],0])))
    (out/"requests.tsv").write_text("\n".join(lines)+"\n")
    dump(out/"requests.json",requests)
    dump(out/"city-attached.json",d)
    proposal=rail_plan(d)
    require({x["street"] for x in proposal["original_flagged_streets"]}=={x["street"] for x in eng["rail_conflicts"]},"rail flag disagreement")
    proposal["source_engineering_sha256"]=sums["engineering.json"]
    proposal["rail_conflicts"]=eng["rail_conflicts"]
    dump(out/"rail-proposal.json",proposal)
    dump(out/"source-receipt.json",receipt)
    print("66 construction/replacement requests; 273 exact lot attachments")
def finish(out):
    requests=json.loads((out/"requests.json").read_text())
    d=json.loads((out/"city-attached.json").read_text())
    designs={}
    for line in (out/"designs.tsv").read_text().splitlines():
        p=line.split("\t")
        q=requests[p[0]]
        require(p[11]==q["lineage"] and p[0] not in designs,"bad chooser result")
        b={"purpose":p[1],"technology":p[2],**dict(zip(["capacity","min_unit_area_cm2","gross_area_budget_cm2","max_storeys","max_height_cm","max_span_cm","max_sections","access_width_cm"],map(int,p[3:11]),strict=True)),"lineage":p[11],"capacity_unit":"dwelling" if p[1]=="Housing" else "simultaneous users/workplaces","resident_places_per_dwelling":6 if p[1]=="Housing" else None,"policy":"provisional A04 v3; housing 100m2 gross per dwelling, other uses 180% of minimum usable area, utility plant equipment reserve 80m2 additional; original 10 utility rejections preserved in artifact 15559020599; no measured historical construction budget"}
        q["brief"]=b
        q["brief_sha256"]=sha((json.dumps(b,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode())
        if p[12]=="OK":
            q["design"]={"kind":p[13],**dict(zip(["floors","sections","width_cm","depth_cm","capacity","gross_area_cm2"],map(int,p[14:]),strict=True))}
            require(q["design"]["capacity"]>=b["capacity"] and q["design"]["gross_area_cm2"]<=b["gross_area_budget_cm2"],"capacity/budget")
            q["chooser_status"]="PASS"
        else:
            q["chooser_status"]="REJECT";q["rejection"]=p[13]
        designs[p[0]]=q
    require(len(designs)==66,"chooser coverage")
    for f in d["frames"]:
        for t in f["towns"]:
            for l in t["lots"]:
                q=designs[l["building"]]
                l["design_brief"]=q["brief"]
                l["design"]=q.get("design")
                l["design_status"]=q["chooser_status"]
                l["design_request_id"]=q["event"]
                l["design_brief_sha256"]=q["brief_sha256"]
                l["construction_brief_sha256"]=sha((json.dumps(q,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode())
                l["retirement_epoch"]=next((r["epoch"] for r in designs.values() if r["parcel"]==l["id"] and r["epoch"]>l["building_epoch"]),None)
                l["natural_support_status"]="verified A03 original natural parcel extrema; threshold and final foundation pending"
    rail=json.loads((out/"rail-proposal.json").read_text())
    d["source_city_sha256"]=CITY_SHA
    d["architecture_chooser_ref"]=A05
    d["engineering_artifact"]=15558111452
    d["engineering_sha256"]=sha((out/"engineering.json").read_bytes())
    d["source_city_artifact"]=15557725673
    d["rail_proposal"]=rail
    d["design_requests"]=list(designs.values())
    d["schema"]="strata-urban-development-v2-diagnostic"
    d["geometry_status"]="actual A05 choose results; proposed rail transfer; not A05 constructed geometry or A03 engineered threshold acceptance"
    dump(out/"city.json",d)
    summary={"construction_requests":len(designs),"chooser_status":dict(Counter(q["chooser_status"] for q in designs.values())),"final_lots":sum(len(t["lots"]) for t in d["frames"][-1]["towns"]),"exact_attachments":273,"final_exact_attachments":63,"foundation_floor_raise_required":sum(q["floor_request_cm"]>q["entrance_cm"][1] for q in designs.values()),"rail_original_flags":19,"rail_remaining_local_centerline_corridor_conflicts":rail["remaining_local_street_corridor_conflicts"],"rail_physical_acceptance":False,"city_sha256":sha((out/"city.json").read_bytes()),"canonical_world":False}
    dump(out/"design-requests.json",designs)
    dump(out/"handoff-summary.json",summary)
    print(json.dumps(summary,indent=2))
    require(summary["chooser_status"]=={"PASS":66},"some historical designs infeasible; inspect preserved report")
if __name__=="__main__":
    if sys.argv[1]=="prepare":prepare(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=="finish":finish(Path(sys.argv[2]))
    else:raise ValueError("invalid mode")
