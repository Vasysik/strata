#!/usr/bin/env python3
"""Actual A04/A03 handoff, exact bytes and independent output verification."""
import csv, hashlib, json, struct, sys, zipfile
from pathlib import Path
PINS={"city":(15558456533,"1a6236ea6e66b24235c59e5d9f421465536ddce4eb99e2bf4ce47e402f5e9680"),"engineering":(15558679532,"80ce7dc1814d9e8b50a51c29c3af348044d0f752856f0b28165bf0e48be6deea"),"selected":(15558808538,"ff644add642743efa757fd1a45de2e614e45401d0ebc04cb5eeb6e59146933a2"),"codec":(15558908868,"5bb50574b12f94985c7fc4f0cc3e7b095f11a6d0c5ea12f09a6004651823ff88")}
WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
CITY="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode()
def archive(root,name):
    p=root/(name+".zip");assert sha(p.read_bytes())==PINS[name][1],name
    z=zipfile.ZipFile(p);assert len(z.namelist())==len(set(z.namelist()))
    if "SHA256SUMS.json" in z.namelist():
        sums=json.loads(z.read("SHA256SUMS.json"))
    elif "SHA256SUMS" in z.namelist():
        sums={n.removeprefix("./"):h for h,n in (l.split(maxsplit=1) for l in z.read("SHA256SUMS").decode().splitlines())}
    else:sums={}
    for n,h in sums.items():assert sha(z.read(n))==h,n
    return z
def points(p):return ";".join(",".join(map(str,x)) for x in p)
def row(*x):return "\t".join(map(str,x))
def prepare(root,out,repo):
    out.mkdir(parents=True,exist_ok=False)
    c,e,s,a=[archive(root,n) for n in PINS]
    raw=c.read("city.json");assert sha(raw)==CITY
    city=json.loads(raw);assert city["canonical_world"] is False
    eng=json.loads(e.read("engineering.json"));review=json.loads(s.read("review.json"));sel=json.loads(s.read("selected-support.json"))
    assert review["context"]["design_city_sha256"]==CITY and eng["source_city_sha256"]==city["source_city_sha256"]
    assert len(sel)==len(eng["lots"])==63
    descriptor=a.read("development/context.bin");assert descriptor[:8]==b"STRDEV01" and len(descriptor)==232
    manifest=descriptor[8:168];assert sha(b"STRATA/world/C1\0"+manifest)==WORLD
    (out/"source-manifest.bin").write_bytes(manifest);(out/"city.json").write_bytes(raw)
    (out/"engineering.json").write_bytes(e.read("engineering.json"))
    (out/"selected-support.json").write_bytes(s.read("selected-support.json"))
    (out/"review.json").write_bytes(s.read("review.json"))
    (out/"road-surface.json").write_bytes(e.read("road-surface.json"))
    (out/"rail-proposal.json").write_bytes(c.read("rail-proposal.json"))
    (out/"inputs.json").write_bytes(canonical(PINS))
    # Context binds all grammar files, exact engineering inputs and adapter.
    paths=sorted((repo/"crates/strata-architecture").rglob("*.rs"))
    paths += [repo/"crates/strata-architecture/Cargo.toml",repo/"experiments/agent-05/city/export.rs",repo/"experiments/agent-05/city/prepare.py"]
    grammar=["STRATA-CITY-GRAMMAR-DEV1","codec=6ca5d952ff516030e6efe0f88d2a5964eb4bdb3d","mesh=2a9454dce2c9524713b254ee45e3f31e29013e8b"]
    grammar += [sha(p.read_bytes())+"  "+p.relative_to(repo).as_posix() for p in paths]
    grammar += [sha((out/n).read_bytes())+"  "+n for n in ["engineering.json","selected-support.json","review.json","inputs.json"]]
    (out/"grammar.txt").write_text("\n".join(grammar)+"\n")
    requests={q["building"]:q for q in city["design_requests"]};assert len(requests)==66
    events={v["id"]:v for v in city["events"]};assert len(events)==208
    support={v["parcel"]:v for v in sel}; er={v["parcel"]:v for v in eng["lots"]}
    roads={v["id"]:v for v in eng["roads"]};assert len(roads)==50
    # Raw construction request includes demand, resources, brief, design and lineage.
    (out/"briefs").mkdir()
    qrows=[];lrows=[];rrows=[]
    for q in sorted(requests.values(),key=lambda x:x["building"]):
        b=q["brief"];d=q["design"];assert q["chooser_status"]=="PASS" and sha(canonical(b))==q["brief_sha256"]
        (out/"briefs"/(q["building"]+".json")).write_bytes(canonical(q))
        qrows.append(row(q["building"],q["use"],q["event"],q["epoch"],q["parcel"],q["lineage"],b["purpose"],b["technology"],*[b[k] for k in ["capacity","min_unit_area_cm2","gross_area_budget_cm2","max_storeys","max_height_cm","max_span_cm","max_sections","access_width_cm"]],*q["footprint_cm"],*q["entrance_cm"],q["grade_min_cm"],q["floor_request_cm"],d["kind"],*[d[k] for k in ["floors","sections","width_cm","depth_cm","capacity","gross_area_cm2"]]))
    for t in city["frames"][-1]["towns"]:
        for street in t["streets"]:
            r=roads[street["id"]]
            assert {tuple(p) for p in street["path_cm"]}=={tuple(p) for p in r["points_cm"]}
            rrows.append(row(t["town"],street["id"],points(r["points_cm"])))
        for l in t["lots"]:
            q=requests[l["building"]];s=support[l["id"]];n=er[l["id"]]
            assert s["building"]==n["building"]==l["building"] and n["state_event"]==l["state_event"]
            assert l["construction"]==q["event"] and l["design"]==q["design"] and l["design_brief"]==q["brief"]
            assert sha(canonical(q))==l["construction_brief_sha256"]
            assert n["natural_anchor_cm"]==l["natural_anchor_cm"] and n["parcel_entrance_cm"]==l["entrance_cm"]
            assert n["approach_cm"]==l["approach_cm"] and n["road_attachment_cm"]==l["road_attachment_cm"]
            assert l["foundation_floor_request_cm"]==n["grade_max_cm"] and l["grade_min_cm"]==n["grade_min_cm"]
            steps=s["source_step_formula_audit"]
            assert len(steps)==(l["foundation_floor_request_cm"]-l["entrance_cm"][1]+9)//10+1
            prev=[p for p in requests.values() if p["parcel"]==l["id"] and p["epoch"]<q["epoch"]]
            prev=max(prev,key=lambda p:p["epoch"]) if prev else None
            if prev:assert prev["event"] in q["predecessors"] or q["lineage"]==prev["event"]
            lrows.append(row(t["town"],l["id"],l["building"],l["construction"],l["state_event"],l["street"],l["born"],l["construction_epoch"],events[l["state_event"]]["epoch"],l["maintenance"],int(l["abandoned"]),*l["natural_anchor_cm"],l["grade_min_cm"],l["grade_max_cm"],l["foundation_floor_request_cm"],points(l["approach_cm"]),",".join(str(x["max_natural_y1000_cm"]) for x in steps),prev["building"] if prev else "-",prev["event"] if prev else "-",prev["epoch"] if prev else 0))
    assert len(lrows)==63 and len(rrows)==50
    for name,rows in [("requests",qrows),("lots",lrows),("roads",rrows),("events",[row(v["id"],v["subject"],v["epoch"],int(v["kind"] in ("construction","replacement"))) for v in events.values()])]:
        (out/(name+".tsv")).write_text("\n".join(sorted(rows))+"\n")
    print("verified exact producer archives, 66 causal briefs, 63 final lots, 50 roads, 208 events")
def verify(inp,out):
    meta=json.loads((out/"context/development.json").read_text());ctx=meta["context_id"]
    assert meta["canonical_world"] is False and meta["source_city_sha256"]==CITY
    assert meta["grammar_receipt_sha256"]==sha((inp/"grammar.txt").read_bytes())
    city=json.loads((inp/"city.json").read_text());support={x["parcel"]:x for x in json.loads((inp/"selected-support.json").read_text())}
    expected={l["id"]:l for t in city["frames"][-1]["towns"] for l in t["lots"]}
    rows=list(csv.DictReader((out/"buildings.tsv").open(),delimiter="\t"));assert len(rows)==63 and {r["parcel"] for r in rows}==set(expected)
    def digest(kind,b):return sha(b"STRATA/record/DEV-CITY-v1\0"+struct.pack("<H",kind)+b)
    total=0;mesh_count=0;portal_count=0;chunks={}
    for r in rows:
        l=expected[r["parcel"]];p=out/"buildings"/r["parcel"];plan=(p/"plan.dev").read_bytes()
        assert plan[:2]==b"\2\0" and plan[2:34].hex()==ctx and digest(4,plan)==r["source_hash"]
        assert r["source_building"]==l["building"] and r["construction"]==l["construction"] and r["state_event"]==l["state_event"]
        assert sha((p/"brief.json").read_bytes())==l["construction_brief_sha256"]
        n=0;seen=set()
        with (p/"colliders.pack").open("rb") as f:
            for c in csv.DictReader((p/"colliders.tsv").open(),delimiter="\t"):
                b=f.read(int(c["bytes"]));assert len(b)==int(c["bytes"]) and digest(7,b)==c["hash"] and b[2:34].hex()==ctx
                assert c["component"] not in seen;seen.add(c["component"]);n+=1
            assert not f.read(1)
        assert n==int(r["components"]);total+=n;portal_count+=int(r["portals"])
        component_set=set()
        for b in csv.DictReader((p/"meshes.tsv").open(),delimiter="\t"):
            raw=(p/b["record"]).read_bytes();gpu=(p/b["gpu"]).read_bytes()
            assert digest(6,raw)==b["hash"] and raw[2:34].hex()==ctx and sha(gpu)==b["gpu_sha256"] and len(gpu)==int(b["indices"])*28
            chunks.setdefault((b["cx"],b["cz"]),set()).add(r["parcel"]);mesh_count+=1
        for c in csv.DictReader((p/"components.tsv").open(),delimiter="\t"):
            component_set.add(c["id"])
        assert component_set==seen
        steps=support[r["parcel"]]["source_step_formula_audit"]
        actual=list(csv.DictReader((p/"steps.tsv").open(),delimiter="\t"))
        assert len(actual)==len(steps)
        previous=l["entrance_cm"][1]
        for x,y in zip(actual,steps):
            assert [int(x[k]) for k in ("x0","z0","x1","z1")]==y["bounds_cm"],(r["parcel"],"profile footprint mismatch")
            top=int(x["top"]);assert top*1000>=y["max_natural_y1000_cm"] and 0<=top-previous<=10
            previous=top
        assert previous==l["foundation_floor_request_cm"]
    assert len(list((out/"buildings").iterdir()))==63
    assert (out/"chooser.tsv").read_text().count("\n")==66
    index={",".join(k):sorted(v) for k,v in sorted(chunks.items())}
    (out/"chunk-index.json").write_bytes(canonical(index))
    result={"context_id":ctx,"canonical_world":False,"source_city_sha256":CITY,"buildings":len(rows),"designs_rechecked":66,"components_and_colliders":total,"mesh_batches":mesh_count,"portals":portal_count,"chunks":len(chunks),"approach_profiles_verified":63,"physical_route_accepted":False}
    (out/"summary.json").write_bytes(canonical(result))
    (out/"SHA256SUMS.json").write_bytes(canonical({p.relative_to(out).as_posix():sha(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}))
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    if sys.argv[1]=="prepare":prepare(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=="verify":verify(*map(Path,sys.argv[2:]))
    else:raise ValueError("mode")
