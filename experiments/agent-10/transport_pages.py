"""Partition the exact A04 transport receipt into tile-scoped render inputs.
No new geometry: every face and vertex is copied, preserving exact rationals.
Approaches share trunk pavement; do not layer an un-unioned approach mesh.
"""
import collections, hashlib, json, pathlib
from fractions import Fraction
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_bytes())
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,separators=(",",":"))+"\n")
WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
CITY="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
CONTEXT="23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70"
def stage(src,site):
    sums=load(src/"SHA256SUMS.json")
    assert len(sums)==10 and set(sums)=={p.name for p in src.iterdir() if p.is_file() and p.name!="SHA256SUMS.json"}
    for k,h in sums.items():assert sha((src/k).read_bytes())==h,k
    assert sha((src/"city.json").read_bytes())==CITY and (src/"city.json").read_bytes()==(site/"history.json").read_bytes()
    hist=load(src/"transport-history.json");transport=load(src/"transport.json");rail=load(src/"rail-mesh.json");road=load(src/"road-union.json")
    assert hist["canonical_world"] is False and hist["source_world"]==WORLD and hist["source_city_sha256"]==CITY
    assert hist["transport_json_sha256"]==sums["transport.json"] and hist["audit"]["road_union_sha256"]==sums["road-union.json"] and hist["audit"]["road_union_triangles"]==7164
    assert transport["context"]["design_city_sha256"]==CITY and transport["context"]["source_world"]==WORLD and transport["summary"]["physical_transport_accepted"] is False
    assert len(road["faces"])==7164 and len(transport["terminals"])==2 and len(transport["candidate_rail_x_y1000_z_cm"])==634
    assert len(hist["transport_events"])==3 and all(e["status"]=="DESIGNED_NOT_BUILT" for e in hist["transport_events"])
    catalog=load(site/"terrain/catalog.json")
    tiles={h:(x,z) for layer,x,z,h,_ in catalog["tiles"] if layer==0}
    assert len(tiles)==3200
    city=load(src/"city.json")
    owners={r["id"] for t in city["frames"][-1]["towns"] for r in t["streets"]}|{"trunk:"+str(i) for i in range(len(city["trunk_cm"])-1)}
    assert set(road["faces_by_owner"])==owners
    pages=collections.defaultdict(list);counts={}
    def add(part,mesh,material,lift):
        rational="vertices_rational_cm" in mesh
        v=mesh["vertices_rational_cm" if rational else "vertices_x_y1000_z_cm"]
        assert mesh.get("render_lift_cm",0)==lift
        assert set(mesh["source_tile_hashes"])<=set(tiles)
        seen=set();count=0
        for f in mesh["faces"]:
            h=f["tile_hash"];assert h in tiles and h in mesh["source_tile_hashes"]
            face=tuple(f["v"]);assert len(face)==3 and len(set(face))==3 and all(type(i) is int and 0<=i<len(v) for i in face)
            key=tuple(sorted(face));assert key not in seen;seen.add(key)
            x,z=f["cell_cm"];assert [x//10000,z//10000]==list(tiles[h]) and x%1000==z%1000==0 and f["half"] in (0,1)
            if part=="road-union":assert f["owners"] and set(f["owners"])<=owners
            def coords(i):
                if rational:
                    q=v[i];assert len(q)==6 and all(type(a) is int for a in q) and all(q[j]>0 for j in (1,3,5))
                    return [str(a) for a in q]
                q=v[i];assert len(q)==3 and all(type(a) is int for a in q)
                return [str(q[0]),"1",str(q[1]),"1000",str(q[2]),"1"]
            points=[coords(i) for i in face]
            a,b,c=[[Fraction(int(q[j]),int(q[j+1])) for j in (0,2,4)] for q in points]
            assert (b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0])<0
            pages[h].append({"part":part,"material":material,"liftCm":lift,"cellCm":[x,z],"half":f["half"],"points":points})
            count+=1
        counts[part]=count
    add("road-union",road,3,0)
    add("rail-bed",rail["bed"],3,0)
    add("rail-left",rail["left_railhead"],4,12)
    add("rail-right",rail["right_railhead"],4,12)
    for t in transport["terminals"]:add("terminal-"+t["name"],t["platform_mesh"],1,0)
    assert counts["road-union"]==7164 and counts["rail-bed"]==transport["summary"]["ballast_triangles"] and counts["rail-left"]+counts["rail-right"]==transport["summary"]["railhead_triangles"]
    dest=site/"transport";dest.mkdir();(dest/"pages").mkdir();(dest/"source").mkdir()
    import shutil
    for name in sorted(sums):shutil.copyfile(src/name,dest/"source"/name)
    shutil.copyfile(src/"SHA256SUMS.json",dest/"source/SHA256SUMS.json")
    index={}
    for h,faces in sorted(pages.items()):
        x,z=tiles[h];name=f"pages/{x}_{z}.json";path=dest/name
        dump(path,{"schema":"strata-a10-transport-page-v1","contextId":CONTEXT,"sourceWorld":WORLD,"citySha256":CITY,"terrainHash":h,"chunk":[x,z],"faces":faces})
        index[f"{x},{z}"]={"path":name,"sha256":sha(path.read_bytes()),"bytes":path.stat().st_size,"terrainHash":h,"triangles":len(faces),"parts":dict(collections.Counter(f["part"] for f in faces)),"materials":dict(collections.Counter(str(f["material"]) for f in faces))}
    assert sum(x["triangles"] for x in index.values())==sum(counts.values())
    dump(dest/"index.json",{"schema":"strata-a10-transport-index-v1","canonicalWorld":False,"contextId":CONTEXT,"sourceWorld":WORLD,"citySha256":CITY,"archiveArtifact":15594041356,"archiveSha256":"732d42399ca21c7a7297b6dedbacc6f8c79c4f8f839785eb8b1cdca9c97f83c8","sourceFiles":sums,"counts":counts,"pages":index,"physicalTransportAccepted":False,"excluded":"terminal approaches retained in source; their trunk overlap requires a joint union receipt; no duplicate road or railway collision"})
    print("Exact transport pages:",len(index),counts)
