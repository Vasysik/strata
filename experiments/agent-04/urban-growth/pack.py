#!/usr/bin/env python3
"""Serialize the Rust plan without adding geometry or changing semantic values."""
import hashlib,json,sys
from collections import Counter
from pathlib import Path
src, raw, out=map(Path,sys.argv[1:])
data=json.loads((src/"input.json").read_text())
frames=[{"epoch":i,"towns":[]} for i in range(7)]
towns={}
events=[]
def ints(s):return [int(v) for v in s.split(",")]
def positions(s):return [ints(v) for v in s.split(";")]
metrics="target_population population housing jobs workshop_jobs mined ore_remaining migration unmet_housing unmet_workshop_jobs rejected_blocks rejected_lots infill expansion replacements lot_count".split()
for line in raw.read_text().splitlines():
    p=line.split("\t")
    if p[0]=="W":
        assert p[1]==data["source_world"]
    elif p[0]=="T":
        e,t=int(p[1]),int(p[2])
        row={"town":t,"origin_cm":[int(p[3]),int(p[4])],"metrics":dict(zip(metrics,map(int,p[5:]),strict=True)),"blocks":[],"streets":[],"lots":[]}
        towns[e,t]=row;frames[e]["towns"].append(row)
    elif p[0]=="R":
        e,t=int(p[1]),int(p[2])
        towns[e,t]["streets"].append({"id":p[3],"event":p[4],"born":int(p[5]),"a_cm":[int(p[6]),int(p[7])],"b_cm":[int(p[8]),int(p[9])],"rail_intersection":bool(int(p[10])),"path_cm":positions(p[11]),"width_cm":800})
    elif p[0]=="B":
        e,t=int(p[1]),int(p[2])
        towns[e,t]["blocks"].append({"id":p[3],"event":p[4],"born":int(p[5]),"corner_cm":[int(p[6]),int(p[7])],"size_cm":10000,"streets":p[8].split(",")})
    elif p[0]=="L":
        e,t=int(p[1]),int(p[2])
        towns[e,t]["lots"].append({"id":p[3],"building":p[4],"event":p[5],"block":p[6],"street":p[7],"use":p[8],"born":int(p[9]),"building_epoch":int(p[10]),"footprint_cm":ints(p[11]),"entrance_cm":positions(p[12])[0],"approach_cm":positions(p[13]),"pad_relief_cm":int(p[14]),"occupancy":int(p[15]),"housing":int(p[16]),"jobs":int(p[17]),"maintenance":int(p[18]),"abandoned":bool(int(p[19])),"grade_delta_cm":0})
    elif p[0]=="E":
        events.append({"id":p[1],"town":int(p[2]),"epoch":int(p[3]),"stage":int(p[4]),"kind":p[5],"subject":p[6],"predecessors":p[7].split(",") if p[7] else []})
    else: raise ValueError(p[0])
assert len(towns)==14
seen={}
for e in events:
    assert e["id"] not in seen and all(seen[p] < (e["epoch"],e["stage"]) for p in e["predecessors"])
    seen[e["id"]]=(e["epoch"],e["stage"])
summary=[]
for f in frames:
    for t in f["towns"]:
        lots=t["lots"]; roads={s["id"]:s for s in t["streets"]}; blocks={b["id"]:b for b in t["blocks"]}
        m=t["metrics"]
        assert m["lot_count"]==len(lots) and sum(l["housing"] for l in lots)==m["housing"]
        assert sum(l["occupancy"] for l in lots)==m["population"]<=m["housing"]
        assert len({l["id"] for l in lots})==len(lots) and len({l["building"] for l in lots})==len(lots)
        reached={tuple(t["origin_cm"])}
        while True:
            new=reached|{tuple(p) for s in roads.values() if tuple(s["a_cm"]) in reached or tuple(s["b_cm"]) in reached for p in [s["a_cm"],s["b_cm"]]}
            if new==reached:break
            reached=new
        assert all(tuple(s["a_cm"]) in reached and tuple(s["b_cm"]) in reached for s in roads.values())
        for s in roads.values():
            assert s["event"] in seen
            for a,b in zip(s["path_cm"],s["path_cm"][1:]):
                run=abs(a[0]-b[0])+abs(a[2]-b[2])
                assert 0<run<=1000 and abs(a[1]-b[1])*1000<=120*run
        for b in blocks.values():
            assert b["event"] in seen and all(s in roads for s in b["streets"])
        for i,l in enumerate(lots):
            assert l["event"] in seen and l["street"] in roads and l["block"] in blocks
            assert l["street"] in blocks[l["block"]]["streets"] and l["approach_cm"][-1]==l["entrance_cm"]
            a=l["approach_cm"][0];road=roads[l["street"]];x,z=a[0],a[2]
            assert min(road["a_cm"][0],road["b_cm"][0])<=x<=max(road["a_cm"][0],road["b_cm"][0])
            assert min(road["a_cm"][1],road["b_cm"][1])<=z<=max(road["a_cm"][1],road["b_cm"][1])
            for a,b in zip(l["approach_cm"],l["approach_cm"][1:]):
                run=abs(a[0]-b[0])+abs(a[2]-b[2])
                assert 0<run<=100 and abs(a[1]-b[1])*1000<=120*run
            x0,z0,x1,z1=l["footprint_cm"];assert x1-x0==z1-z0==2400 and l["pad_relief_cm"]<=200
            for other in lots[i+1:]:
                xx0,zz0,xx1,zz1=other["footprint_cm"]
                assert x1<=xx0 or xx1<=x0 or z1<=zz0 or zz1<=z0
        uses=Counter(l["use"] for l in lots)
        summary.append({"epoch":f["epoch"],"town":t["town"],**m,"blocks":len(blocks),"streets":len(roads),"abandoned":sum(l["abandoned"] for l in lots),"uses":dict(sorted(uses.items())),"occupied_footprint_m2":len(lots)*576,"planned_block_area_m2":len(blocks)*10000})
for t in frames[5]["towns"]:
    assert len(t["lots"])>4 and len(t["blocks"])>1
    assert any(l["use"]=="workshop" for l in t["lots"])
    assert any(l["use"]=="school" for l in t["lots"])
    assert any(l["born"]==1 for l in t["lots"])
for t in frames[6]["towns"]:
    assert any(l["abandoned"] for l in t["lots"])
out.mkdir(parents=True,exist_ok=True)
data.update({"schema":"strata-urban-development-v1","canonical_world":False,"frames":frames,"events":events,"road_activation_epoch":2,"rail_activation_epoch":3,"geometry_status":"natural sampled footprint and approach; construction and engineered road/rail crossing not yet accepted"})
(out/"city.json").write_text(json.dumps(data,separators=(",",":"),sort_keys=True)+"\n")
(out/"metrics.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")
(out/"source-input.json").write_text((src/"input.json").read_text())
# Chunk index includes every building footprint intersection; not generated geometry.
chunks={}
for t in frames[-1]["towns"]:
    for l in t["lots"]:
        x0,z0,x1,z1=l["footprint_cm"]
        for cx in range(x0//10000,(x1-1)//10000+1):
            for cz in range(z0//10000,(z1-1)//10000+1):
                chunks.setdefault(f"{cx},{cz}",[]).append(l["building"])
(out/"chunk-index.json").write_text(json.dumps({k:sorted(v) for k,v in sorted(chunks.items())},indent=2)+"\n")
print(json.dumps({"events":len(events),"frames":len(frames),"final":summary[-2:],"sha256":hashlib.sha256((out/"city.json").read_bytes()).hexdigest()},indent=2))
