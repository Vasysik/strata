#!/usr/bin/env python3
"""Verify producer inputs and package actual Rust organic candidate output."""
import hashlib,json,sys,zipfile
from pathlib import Path
WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
CITY="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,separators=(",",":"))+"\n")
def prepare(city,history,out):
    assert sha(city.read_bytes())=="8718b71d9c4ba61a8acf97e22dd858bfb4a4109fec8dfb07e64b84ac02e6850e"
    assert sha(history.read_bytes())=="65795593acb2651c78384ebceceae6962204b95c201de03ae9c7b7b44e1ef051"
    out.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(city) as c,zipfile.ZipFile(history) as h:
        for line in c.read("SHA256SUMS").decode().splitlines():
            d,p=line.split(maxsplit=1);assert sha(c.read(p.removeprefix("./")))==d
        sums=json.loads(h.read("hashes.json"));assert len(sums)==144 and all(sha(h.read(p))==d for p,d in sums.items())
        raw=c.read("city.json");assert sha(raw)==CITY
        d=json.loads(raw);assert d["source_world"]==WORLD
        for n in ["manifest.bin","generator.txt","params.txt"]:(out/n).write_bytes(h.read("genesis/"+n))
        rows=[]
        for t in d["towns"]:
            i=t["town"]
            targets=[f["towns"][i]["metrics"]["target_population"] for f in d["frames"]]
            rows.append("\t".join(map(str,[i,*t["origin_cm"],*targets])))
        (out/"input.tsv").write_text("\n".join(rows)+"\n")
        dump(out/"source.json",{"source_world":WORLD,"regression_city_sha256":CITY,"source_archives":[15593211974,15547627902],"natural_hydrology_quality":0,"demand_policy":"actual upstream town population targets; organic local zoning coefficients provisional"})
def points(s):return [[int(v) for v in p.split(",")] for p in s.split(";")]
def finish(inp,raw,out):
    d=json.loads((inp/"source.json").read_text())
    towns=[{"town":i,"frames":[],"streets":[],"lots":[],"regions":[]} for i in range(2)]
    routes={}
    for line in raw.read_text().splitlines():
        p=line.split("\t")
        if p[0]=="W":
            assert p[1]==WORLD;d["planning_context_hash"]=p[2]
        elif p[0]=="R":routes[p[1]]={"cost":int(p[2]),"length_cm":int(p[3]),"max_grade_permille":int(p[4]),"points_cm":points(p[5]),"engineering_accepted":False}
        elif p[0]=="X":routes[p[1]]={"rejection":p[2]}
        else:
            t=towns[int(p[1])]
            if p[0]=="F":t["frames"].append(dict(zip(["epoch","population_target","housed","housing","workshop_jobs","public_capacity","street_count","lot_count"],map(int,p[2:]),strict=True)))
            elif p[0]=="S":t["streets"].append({"id":p[2],"predecessor_street":None if p[3]=="-" else p[3],"born":int(p[4]),"width_cm":int(p[5]),"path_cm":points(p[6])})
            elif p[0]=="L":t["lots"].append({"id":p[2],"street":p[3],"born":int(p[4]),"purpose":p[5],"capacity":int(p[6]),"width_cm":int(p[7]),"depth_cm":int(p[8]),"sampled_min_cm":int(p[9]),"sampled_max_cm":int(p[10]),"corners_cm":points(p[11]),"access_cm":points(p[12]),"engineering_accepted":False})
            elif p[0]=="M":t["regions"].append({"region":points(p[2])[0],"street_ids":p[3].split(",") if p[3] else [],"lot_ids":p[4].split(",") if p[4] else []})
            else:raise ValueError(p[0])
    def diagonal(p):return any(a[0]!=b[0] and a[1]!=b[1] for a,b in zip(p,p[1:]))
    assert diagonal(routes["road"]["points_cm"])
    if "rail-candidate" in routes:
        road=routes["road"]["points_cm"];rail=routes["rail-candidate"]["points_cm"]
        assert not set(map(tuple,road)) & set(map(tuple,rail))
        def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        def intersects(a,b,c,d):return cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0
        assert not any(intersects(a,b,c,d) for a,b in zip(road,road[1:]) for c,d in zip(rail,rail[1:]))
        assert routes["west-transfer"]["points_cm"][0]==road[0] and routes["west-transfer"]["points_cm"][-1]==rail[0]
        assert routes["east-transfer"]["points_cm"][0]==road[-1] and routes["east-transfer"]["points_cm"][-1]==rail[-1]
        for name in ("west-transfer","east-transfer"):
            path=routes[name]["points_cm"]
            assert set(map(tuple,path)) & set(map(tuple,rail))=={tuple(path[-1])}
            assert not any(intersects(a,b,c,d) for a,b in zip(path,path[1:]) for c,d in zip(rail,rail[1:]))
        assert routes["rail-candidate"]["max_grade_permille"]<=35
    for t in towns:
        assert len(t["frames"])==7 and t["lots"]
        roads={}
        nodes=set()
        for s in t["streets"]:
            assert s["id"] not in roads
            assert s["predecessor_street"] is None or s["predecessor_street"] in roads
            if nodes:assert tuple(s["path_cm"][0]) in nodes
            nodes.update(map(tuple,s["path_cm"]));roads[s["id"]]=s
        for l in t["lots"]:
            assert l["street"] in roads and roads[l["street"]]["born"]<=l["born"]
            a,b=roads[l["street"]]["path_cm"]
            assert l["access_cm"][0]==[(a[0]+b[0])//2,(a[1]+b[1])//2]
            assert l["sampled_max_cm"]-l["sampled_min_cm"]<=200
        assert t["frames"][-1]["lot_count"]==len(t["lots"])
    summary={"macro_road_diagonal_segments":sum(diagonal([a,b]) for a,b in zip(routes["road"]["points_cm"],routes["road"]["points_cm"][1:])),
             "streets":sum(len(t["streets"]) for t in towns),"lots":sum(len(t["lots"]) for t in towns),
             "diagonal_streets":sum(diagonal(s["path_cm"]) for t in towns for s in t["streets"]),
             "oriented_lots":sum(diagonal(l["corners_cm"]) for t in towns for l in t["lots"]),
             "parcel_dimensions":sorted({(l["width_cm"],l["depth_cm"]) for t in towns for l in t["lots"]}),
             "final_towns":[t["frames"][-1] for t in towns],
             "separate_rail_candidate": "rail-candidate" in routes,"hydrology_or_transport_engineering_accepted":False,"canonical_world":False}
    assert summary["diagonal_streets"]>0 and summary["oriented_lots"]>0 and len(summary["parcel_dimensions"])>1
    d.update({"schema":"strata-organic-planning-development-v1","canonical_world":False,"routes":routes,"towns":towns,"summary":summary,
              "limitations":"bounded two-town natural-input regression; rail alignment only, no clearance or curve receipt; sampled oriented lots need full engineering, polygon blocks and settlement merger still open; no new WorldId"})
    dump(out/"organic-city.json",d);dump(out/"summary.json",summary);print(json.dumps(summary,indent=2))
if sys.argv[1]=="prepare":prepare(*map(Path,sys.argv[2:]))
elif sys.argv[1]=="finish":finish(*map(Path,sys.argv[2:]))
else:raise ValueError("mode")
