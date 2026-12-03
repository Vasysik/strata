"""Exact A05 producer intake. No generated geometry, hash aliases or new WorldId."""
import argparse, ast, csv, hashlib, heapq, itertools, json, math, struct, subprocess
from pathlib import Path
WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
CITY="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
CONTEXT="23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70"
GRAMMAR="8668af7ef9d259fea360f58518ab768b3a66041b75ddd24ceee9d5932c67f09d"
DESC="d0d1c0dfb3c6edc171e2bd6546130110ed9ea1dbf295a3dbd7f36fe546dbfd3a"
RECEIPT="1b462054220b56e764870e634806d80073acef42ebccf55f94d8d72cd2c21582"
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_bytes())
def rows(p):
    with p.open() as f:return list(csv.DictReader(f,delimiter="\t"))
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n")
def digest(k,b):return sha(b"STRATA/record/DEV-CITY-v1\0"+struct.pack("<H",k)+b)
def chunk(p):return f"{p[0]//10000},{p[2]//10000}"
def expand(p,margin=1200):
    x,_,z=p
    return {f"{a},{b}" for a in range((x-margin)//10000,(x+margin)//10000+1) for b in range((z-margin)//10000,(z+margin)//10000+1)}
def window(p,index,plans):
    keys=expand(p);lots=set()
    while True:
        before=(len(keys),len(lots))
        lots.update(q for k in keys for q in index.get(k,[]))
        keys.update(k for q in lots for k in plans[q]["chunks"])
        if before==(len(keys),len(lots)):break
    return keys,lots
def global_point(origin,p):return tuple(a+b for a,b in zip(origin,p))
def room_contains(p,r,origin):
    return all(a+o<=v<b+o for v,a,b,o in zip(p,r["min"],r["max"],origin))
def route_graph(roads):
    graph={}
    for road in roads:
        pts=[tuple(p) for p in road["points_cm"]]
        for a,b in zip(pts,pts[1:]):
            if a==b:continue
            w=math.dist(a,b)
            graph.setdefault(a,[]).append((b,w));graph.setdefault(b,[]).append((a,w))
    return graph
def shortest(g,start,end):
    if start not in g or end not in g:return None
    d={start:0};parent={};q=[(0,start)]
    while q:
        cost,a=heapq.heappop(q)
        if cost!=d[a]:continue
        if a==end:
            path=[a]
            while a!=start:a=parent[a];path.append(a)
            return cost,path[::-1]
        for b,w in g[a]:
            n=cost+w
            if n<d.get(b,float("inf")):d[b]=n;parent[b]=a;heapq.heappush(q,(n,b))
    return None
def sample(points,step=70):
    out=[]
    for a,b in zip(points,points[1:]):
        if not out:out.append(list(a))
        n=max(1,math.ceil(math.hypot(b[0]-a[0],b[2]-a[2])/step))
        for i in range(1,n+1):
            p=[round(x+(y-x)*i/n) for x,y in zip(a,b)]
            if p!=out[-1]:out.append(p)
    return out or [list(points[0])]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("geometry",type=Path);p.add_argument("strict_city",type=Path);p.add_argument("projector",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();g=a.geometry
    assert sha((g/"SHA256SUMS.json").read_bytes())==RECEIPT
    sums=load(g/"SHA256SUMS.json");assert len(sums)==898
    assert set(sums)=={f.relative_to(g).as_posix() for f in g.rglob("*") if f.is_file() and f.name!="SHA256SUMS.json"}
    for k,h in sums.items():assert sha((g/k).read_bytes())==h,k
    city_raw=(g/"city.json").read_bytes();assert sha(city_raw)==CITY and city_raw==(a.strict_city/"city.json").read_bytes()
    city=json.loads(city_raw);assert city["canonical_world"] is False and city["source_world"]==WORLD
    ctx=load(g/"context/development.json");desc=(g/"context/context.bin").read_bytes();grammar=(g/"grammar.txt").read_bytes()
    assert ctx["canonical_world"] is False and ctx["context_id"]==CONTEXT and ctx["source_city_sha256"]==CITY and ctx["grammar_receipt_sha256"]==GRAMMAR
    assert sha(desc)==DESC and sha(grammar)==GRAMMAR and desc[:8]==b"STRDEV01" and len(desc)==232
    assert desc[8:168]==(g/"source-manifest.bin").read_bytes() and desc[168:200].hex()==CITY and desc[200:232].hex()==GRAMMAR
    assert sha(b"STRATA/world/C1\0"+(g/"context/dev-manifest.bin").read_bytes())==CONTEXT
    for name in ("engineering.json","selected-support.json","review.json","inputs.json"):
        assert f"{sha((g/name).read_bytes())}  {name}" in grammar.decode().splitlines()
    eng=load(g/"engineering.json");rev=load(g/"review.json")
    assert eng["source_city_sha256"]==city["source_city_sha256"] and rev["context"]["design_city_sha256"]==CITY
    lots={l["id"]:l for t in city["frames"][-1]["towns"] for l in t["lots"]};events={e["id"]:e for e in city["events"]}
    assert len(lots)==63 and len(events)==208 and len(eng["roads"])==50
    index=load(g/"chunk-index.json");assert len(index)==24
    plans={};entry_candidates=[]
    a.out.mkdir(parents=True,exist_ok=False)
    for row in rows(g/"buildings.tsv"):
        parcel=row["parcel"];l=lots[parcel];folder=g/"buildings"/parcel
        raw=(folder/"plan.dev").read_bytes()
        assert digest(4,raw)==row["source_hash"] and raw[:2]==b"\x02\x00" and raw[2:34].hex()==CONTEXT
        assert row["source_building"]==l["building"] and row["construction"]==l["construction"] and row["state_event"]==l["state_event"]
        assert sha((folder/"brief.json").read_bytes())==l["construction_brief_sha256"]
        result=json.loads(subprocess.check_output([str(a.projector.resolve()),str(g/"context/context.bin"),str(g/"city.json"),str(g/"grammar.txt"),str(folder/"plan.dev"),str(folder/"brief.json")]))
        for k,rk in [("contextId",None),("sourceHash","source_hash"),("building","building_id"),("parcel","parcel"),("sourceBuilding","source_building"),("construction","construction"),("stateEvent","state_event")]:
            assert result[k]==(CONTEXT if rk is None else row[rk]),(parcel,k)
        colliders=[];offset=0;pack=(folder/"colliders.pack").read_bytes()
        for c in rows(folder/"colliders.tsv"):
            n=int(c["bytes"]);b=pack[offset:offset+n];assert len(b)==n and digest(7,b)==c["hash"];colliders.append({"hash":c["hash"],"offset":offset,"length":n});offset+=n
        assert offset==len(pack) and len(colliders)==int(row["components"])==result["components"]
        meshes=[]
        for m in rows(folder/"meshes.tsv"):
            b=(folder/m["record"]).read_bytes();gpu=(folder/m["gpu"]).read_bytes();assert digest(6,b)==m["hash"] and sha(gpu)==m["gpu_sha256"] and len(gpu)==int(m["indices"])*28
            count={}
            for (mat,) in struct.iter_unpack("<f",b"".join(gpu[i+24:i+28] for i in range(0,len(gpu),28))):
                assert mat==int(mat) and 1<=mat<=6;count[str(int(mat))]=count.get(str(int(mat)),0)+1
            meshes.append({"hash":m["hash"],"file":m["record"],"part":m["part"],"rawSha256":sha(b),"length":len(b),"gpuSha256":m["gpu_sha256"],"count":int(m["indices"]),"materials":count,"origin":[str(int(m["cx"])*10000),str(result["origin"][1]),str(int(m["cz"])*10000)],"chunk":f'{m["cx"]},{m["cz"]}'})
        chunks=sorted({m["chunk"] for m in meshes});assert chunks==sorted(k for k,v in index.items() if parcel in v)
        result.update({"use":row["use"],"abandoned":l["abandoned"],"ageEpoch":city["frames"][-1]["epoch"]-l["construction_epoch"],"chunks":chunks,"planSha256":sha(raw),"planLength":len(raw),"colliderSha256":sha(pack),"colliderLength":len(pack),"colliders":colliders,"meshes":meshes})
        plans[parcel]=result
        # Exact producer entrance path followed by its actual portal waypoints.
        by_portal={x["id"]:x for x in result["portals"]}
        for e in rows(folder/"entry-paths.tsv"):
            portal=by_portal[e["portal"]]
            if portal["blocked"] or portal["from"]!="0"*64:continue
            route=[tuple(x) for x in ast.literal_eval(e["global_path_cm"])]
            if not route or route[0]!=tuple(l["road_attachment_cm"]):continue
            for v in portal["waypoints"]:
                q=global_point(result["origin"],v)
                if q==route[-1]:continue
                # A05 entry path already terminates on the door, only append
                # remaining interior waypoints after that exact door point.
            wp=[global_point(result["origin"],v) for v in portal["waypoints"]]
            if route[-1] not in wp:continue
            route+=wp[wp.index(route[-1])+1:]
            matches=[r for r in result["rooms"] if room_contains(route[-1],r,result["origin"])]
            if len(matches)==1 and matches[0]["id"]==portal["to"]:
                entry_candidates.append({"parcel":parcel,"path":route,"room":matches[0]["id"],"plan":result["sourceHash"],"use":row["use"]})
    assert len(plans)==63 and len({p["sourceHash"] for p in plans.values()})==63
    assert sum(p["components"] for p in plans.values())==19931
    assert sum(len(p["meshes"]) for p in plans.values())==126
    assert sum(len(p["rooms"]) for p in plans.values())==1747
    graph=route_graph(eng["roads"])
    candidates=[]
    for x,y in itertools.combinations(entry_candidates,2):
        if x["parcel"]==y["parcel"] or chunk(x["path"][0])==chunk(y["path"][0]):continue
        road=shortest(graph,x["path"][0],y["path"][0])
        if not road:continue
        length,roadpath=road
        if length>35000:continue
        path=sample(x["path"]+x["path"][-2::-1]+roadpath[1:]+y["path"][1:])
        maxplans=max(len(window(p,index,plans)[1]) for p in path)
        maxranges=max(len(k)+sum(len(plans[q]["meshes"]) for q in v) for k,v in (window(p,index,plans) for p in path))
        candidates.append((maxplans,maxranges,length,0 if x["use"]!=y["use"] else 1,x["parcel"],y["parcel"],x,y,roadpath))
    assert candidates,"no actual cross-building route candidate"
    best=min(candidates,key=lambda v:v[:6]);maxplans,maxranges,length,_,_,_,x,y,roadpath=best
    route=[]
    for tag,points in [("first-enter",x["path"]),("first-exit",x["path"][::-1]),("street",roadpath),("second-enter",y["path"]),("second-exit",y["path"][::-1])]:
        coords=sample(points)
        for i,pt in enumerate(coords):
            item={"phase":tag,"feet":pt,"strict":i==len(coords)-1}
            if item["strict"] and tag.endswith("enter"):item.update({"discoverPlan":x["plan"] if tag.startswith("first") else y["plan"],"room":x["room"] if tag.startswith("first") else y["room"]})
            route.append(item)
    result={"schema":"strata-a10-dev-city-intake-v1","canonicalWorld":False,"contextId":CONTEXT,"sourceWorld":WORLD,"citySha256":CITY,"grammarSha256":GRAMMAR,"descriptorSha256":DESC,"geometryReceipt":RECEIPT,"plans":plans,"chunkIndex":index,"spawn":list(x["path"][0]),"route":route,"routeBudget":{"maxPlans":maxplans,"maxRanges":maxranges,"streetLengthCm":round(length),"entryCandidates":len(entry_candidates)}}
    dump(a.out/"city-catalog.json",result)
    dump(a.out/"city-intake.json",{k:v for k,v in result.items() if k not in ("plans","chunkIndex","route")} | {"buildings":len(plans),"components":19931,"meshBatches":126,"routePoints":len(route),"actualPhysicalRouteAccepted":False})
    print(json.dumps(load(a.out/"city-intake.json"),indent=2))
if __name__=="__main__":main()
