#!/usr/bin/env python3
"""Independent audit of actual A05 DEV geometry against original C1 terrain.

Verify original component/collider bytes, not A05's construction formulas.
No generator, no replacement solids, no claim of swept-body traversal.
"""
import csv
import importlib.util
import io
import json
import struct
import sys
import zipfile
from collections import Counter
from pathlib import Path

spec=importlib.util.spec_from_file_location("eng",Path(__file__).with_name("city-engineering.py"))
eng=importlib.util.module_from_spec(spec)
spec.loader.exec_module(eng)

A05_ZIP="f87392f3143797d47b139d4be0f0379b442069841931e5e74890743430110a8c"
CONTEXT="23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70"
CITY="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"

def read_rows(z,p):
    return list(csv.DictReader(io.StringIO(z.read(p).decode()),delimiter="\t"))

def digest(k,b):
    return eng.sha(b"STRATA/record/DEV-CITY-v1\0"+struct.pack("<H",k)+b)

def global_bounds(o,b):
    return tuple(o[i%3]+v for i,v in enumerate(b))

def rect(b):
    return (b[0],b[2],b[3],b[5])

def unionarea(rects):
    xs=sorted({x for a,b,c,d in rects for x in (a,c)})
    zs=sorted({z for a,b,c,d in rects for z in (b,d)})
    return sum((c-a)*(d-b) for a,c in zip(xs,xs[1:]) for b,d in zip(zs,zs[1:]) if any(x<=a and c<=u and z<=b and d<=v for x,z,u,v in rects))

def extrema(n,rect):
    # Intersect each actual solid footprint with the original 10m source
    # triangles, not a resampled or regenerated surface.
    x0,z0,x1,z1=rect
    assert x0<x1 and z0<z1
    pts=set();refs=set()
    for a in range(x0//1000*1000,(x1-1)//1000*1000+1,1000):
        for b in range(z0//1000*1000,(z1-1)//1000*1000+1,1000):
            l,r=max(a,x0),min(a+1000,x1)
            t,d=max(b,z0),min(b+1000,z1)
            diag=a+b+1000
            pts.update((x,z) for x in (l,r) for z in (t,d))
            pts.update((x,diag-x) for x in (l,r) if t<=diag-x<=d)
            pts.update((diag-z,z) for z in (t,d) if l<=diag-z<=r)
            refs.add(n.hashes[a//10000,b//10000])
    h=[n.numerator(*p) for p in pts]
    return min(h),max(h),len(pts),refs

def audit(runtime,archive,out,reverse):
    n=eng.Natural(runtime)
    assert eng.sha(archive.read_bytes())==A05_ZIP
    with zipfile.ZipFile(archive) as a:
        sums=json.loads(a.read("SHA256SUMS.json"))
        assert len(sums)==898 and set(a.namelist())==set(sums)|{"SHA256SUMS.json"}
        assert all(eng.sha(a.read(k))==v for k,v in sums.items())
        raw=a.read("city.json")
        assert eng.sha(raw)==CITY
        city=json.loads(raw)
        assert city["canonical_world"] is False and city["source_world"]==eng.WORLD and city["source_city_sha256"]==eng.CITY_SHA
        ctx=json.loads(a.read("context/development.json"))
        assert ctx["canonical_world"] is False and ctx["context_id"]==CONTEXT and ctx["source_city_sha256"]==CITY
        assert eng.sha(a.read("context/context.bin"))=="d0d1c0dfb3c6edc171e2bd6546130110ed9ea1dbf295a3dbd7f36fe546dbfd3a"
        lots={l["id"]:l for t in city["frames"][-1]["towns"] for l in t["lots"]}
        support={x["parcel"]:x for x in json.loads(a.read("review.json"))["lots"]}
        original={l["id"]:l for t in json.loads(n.city)["frames"][-1]["towns"] for l in t["lots"]}
        assert set(lots)==set(support)==set(original) and len(lots)==63
        records=read_rows(a,"buildings.tsv")
        assert len(records)==63 and {r["parcel"] for r in records}==set(lots)
        result=[];counts=Counter()
        for row in sorted(records,key=lambda r:r["parcel"],reverse=reverse):
            k=row["parcel"];l=lots[k];p="buildings/"+k+"/"
            for f in ("footprint_cm","entrance_cm","approach_cm","street","building","event","grade_delta_cm"):
                assert l[f]==original[k][f]
            assert l["grade_delta_cm"]==0 and row["source_building"]==l["building"] and row["construction"]==l["construction"] and row["state_event"]==l["state_event"]
            raw=a.read(p+"plan.dev")
            assert raw[:2]==b"\x02\0" and raw[2:34].hex()==CONTEXT and digest(4,raw)==row["source_hash"]
            assert raw[34:66].hex()==row["building_id"] and raw[66:98].hex()==k and raw[98:130].hex()==l["construction"]
            assert eng.sha(a.read(p+"brief.json"))==l["construction_brief_sha256"]
            origin=struct.unpack_from("<3q",raw,130)
            num=struct.unpack_from("<I",raw,206)[0]
            assert num==int(row["components"]) and 0<num<=65536 and 210+84*num<=len(raw)
            comps={}
            for i in range(num):
                j=210+84*i
                cid=raw[j:j+32].hex()
                role,mat=struct.unpack_from("<HH",raw,j+32)
                b=global_bounds(origin,struct.unpack_from("<6q",raw,j+36))
                assert cid not in comps and all(b[i]<b[i+3] for i in range(3))
                comps[cid]=(role,mat,b)
            projected=read_rows(a,p+"components.tsv")
            assert len(projected)==num and {c["id"] for c in projected}==set(comps)
            for c in projected:
                assert comps[c["id"]]==(int(c["role"]),int(c["material"]),tuple(int(c[x]) for x in ("x0","y0","z0","x1","y1","z1")))
            packed=a.read(p+"colliders.pack")
            offset=0;seen=set()
            for c in read_rows(a,p+"colliders.tsv"):
                size=int(c["bytes"]);b=packed[offset:offset+size];offset+=size
                assert len(b)==207 and b[:2]==b"\x02\0" and digest(7,b)==c["hash"] and b[2:34].hex()==CONTEXT
                assert b[34:66].hex()==c["id"] and b[66:98].hex()==c["component"] and b[98:130].hex()==row["source_hash"]
                assert b[154]==0 and struct.unpack_from("<I",b,203)==(0,) and c["component"] not in seen
                assert global_bounds(struct.unpack_from("<3q",b,130),struct.unpack_from("<6q",b,155))==comps[c["component"]][2]
                seen.add(c["component"])
            assert offset==len(packed) and seen==set(comps)
            counts["colliders"]+=len(seen)
            for m in read_rows(a,p+"meshes.tsv"):
                b=a.read(p+m["record"]);gpu=a.read(p+m["gpu"])
                assert b[:2]==b"\x02\0" and digest(6,b)==m["hash"] and b[2:34].hex()==CONTEXT and b[50:82].hex()==row["source_hash"] and eng.sha(gpu)==m["gpu_sha256"]
                counts["meshes"]+=1
            floor=l["foundation_floor_request_cm"]
            foots=[b for role,mat,b in comps.values() if role==6]
            fr=support[k]["footprint_cm"]
            area=(fr[2]-fr[0])*(fr[3]-fr[1])
            assert foots and unionarea([rect(b) for b in foots])==area
            assert all(fr[0]<=b[0]<b[3]<=fr[2] and fr[1]<=b[2]<b[5]<=fr[3] for b in foots)
            fembed=[];fclear=[];refs=set();npoints=0;open_area=0
            for b in foots:
                lo,hi,np,rr=extrema(n,rect(b));npoints+=np;refs|=rr
                fembed.append(lo-b[1]*1000);fclear.append(floor*1000-hi)
                assert b[4]==floor-15
                slabs=[rect(s) for _,_,s in comps.values() if s[1]==b[4] and s[4]==floor and b[0]<=s[0]<s[3]<=b[3] and b[2]<=s[2]<s[5]<=b[5]]
                # Architectural slab openings (e.g. stairwell) are explicitly
                # reported rather than silently treating a full solid as floor.
                gap=(b[3]-b[0])*(b[5]-b[2])-unionarea(slabs)
                assert gap>=0
                open_area+=gap
                counts["slab_open_footings"]+=bool(gap)
            assert min(fembed)>=0 and min(fclear)>=0
            st=[];prev=l["entrance_cm"][1];stepemb=[];stepclear=[];rises=[]
            for s in read_rows(a,p+"steps.tsv"):
                rr=tuple(int(s[x]) for x in ("x0","z0","x1","z1"));top=int(s["top"])
                matches=[b for _,_,b in comps.values() if rect(b)==rr and b[4]==top]
                assert len(matches)==1
                bb=matches[0]
                lo,hi,np,rrs=extrema(n,rr);refs|=rrs;npoints+=np
                stepemb.append(lo-bb[1]*1000);stepclear.append(top*1000-hi);rises.append(top-prev)
                prev=top;st.append(bb)
            assert st and prev==floor and min(stepemb)>=0 and min(stepclear)>=0 and min(rises)>=0 and max(rises)<=10
            # Verify physical tread footprint sequence, including all 4m of
            # setback. Use actual AABBs and original boundary orientation.
            start=l["approach_cm"][0];e=l["entrance_cm"]
            axis=0 if start[0]!=e[0] else 2
            assert (start[0]!=e[0])!=(start[2]!=e[2])
            sign=1 if e[axis]>start[axis] else -1
            other=2-axis
            spans=[sorted([(b[axis]-e[axis])*sign,(b[axis+3]-e[axis])*sign]) for b in st]
            assert spans[0][0]==0 and spans[-1][1]==400 and all(a[1]==b[0] for a,b in zip(spans,spans[1:]))
            assert all(b[other]<=e[other]<=b[other+3] for b in st)
            pathpts=0;boundary=0;routes=0
            for pth in read_rows(a,p+"entry-paths.tsv"):
                path=json.loads(pth["global_path_cm"]);routes+=1
                assert path[:len(l["approach_cm"])]==l["approach_cm"]
                pathpts+=len(path)
                for i,(x,h,z) in enumerate(path):
                    natural=n.numerator(x,z)//1000
                    if i<len(l["approach_cm"]):
                        assert natural==h
                    else:
                        supports=[b[4] for b in st if b[0]<=x<=b[3] and b[2]<=z<=b[5]]
                        assert max([natural]+supports)==h
                    hits=[b for _,_,b in comps.values() if b[0]<=x<b[3] and b[1]<=h+1<b[4] and b[2]<=z<b[5]]
                    if hits:
                        # Natural boundary y remains in the upstream path.
                        # A first tread above it is a step-up requirement,
                        # NOT a validated controller move or a teleport.
                        assert i==len(l["approach_cm"])-1 and all(b in st and 0<=b[4]-h<=10 for b in hits)
                        boundary+=1
            assert routes>0
            counts.update({"lots":1,"footings":len(foots),"steps":len(st),"support_extrema_points":npoints,"entry_path_points":pathpts,"entry_routes":routes,"boundary_stepup_nodes":boundary,"slab_open_area_cm2":open_area})
            result.append({"parcel":k,"source_building":l["building"],"plan_hash":row["source_hash"],"footings":len(foots),"steps":len(st),"min_footing_embed_y1000_cm":min(fembed),"min_floor_clearance_y1000_cm":min(fclear),"min_step_embed_y1000_cm":min(stepemb),"min_step_clearance_y1000_cm":min(stepclear),"max_riser_cm":max(rises),"entry_path_points":pathpts,"boundary_stepup_nodes":boundary,"slab_open_area_cm2":open_area,"source_tiles":sorted(refs)})
    assert counts["lots"]==63 and counts["footings"]==63 and counts["steps"]==184 and counts["colliders"]==19931 and counts["meshes"]==126
    result.sort(key=lambda r:r["parcel"])
    summary={**counts,"min_footing_embed_y1000_cm":min(r["min_footing_embed_y1000_cm"] for r in result),"min_floor_clearance_y1000_cm":min(r["min_floor_clearance_y1000_cm"] for r in result),"min_step_embed_y1000_cm":min(r["min_step_embed_y1000_cm"] for r in result),"min_step_clearance_y1000_cm":min(r["min_step_clearance_y1000_cm"] for r in result),"max_riser_cm":max(r["max_riser_cm"] for r in result),"natural_grade_changes":0,"physical_route_accepted":False}
    out.mkdir(parents=True,exist_ok=False)
    eng.dump(out/"support.json",{"source_world":eng.WORLD,"canonical_world":False,"context_id":CONTEXT,"source_a05_zip_sha256":A05_ZIP,"source_runtime_zip_sha256":eng.RUNTIME_ZIP,"city_sha256":CITY,"scope":"Actual binary role6 footing and tread/collider support, point routes; architectural openings reported, swept-body movement pending.","lots":result,"summary":summary})
    eng.dump(out/"summary.json",summary)
    with (out/"support.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=result[0].keys());w.writeheader()
        w.writerows({**r,"source_tiles":";".join(r["source_tiles"])} for r in result)
    eng.dump(out/"SHA256SUMS.json",{p.name:eng.sha(p.read_bytes()) for p in sorted(out.iterdir())})
    print(json.dumps(summary,indent=2,sort_keys=True))

if __name__=="__main__":
    audit(*map(Path,sys.argv[1:4]),"--reverse" in sys.argv[4:])
