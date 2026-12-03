#!/usr/bin/env python3
"""Independent audit of actual baseline and new development candidate."""
import ast,csv,hashlib,io,json,struct,sys,zipfile,collections
from pathlib import Path
BASE="f87392f3143797d47b139d4be0f0379b442069841931e5e74890743430110a8c"
HOUSING={"cottage","worker-housing","panel-nine"}
FUNCTIONS={"school":{"circulation","classroom","practical_classroom","staff_and_learning"},"clinic":{"circulation","consultation","treatment","triage_waiting","clinical_support"},"workshop":{"loading_dispatch","production_hall","tool_and_material_store"},"heating":{"boiler_hall","pump_service"},"substation":{"switchgear_hall","electrical_service"}}
def sha(b):return hashlib.sha256(b).hexdigest()
def rows(b):return list(csv.DictReader(io.StringIO(b.decode()),delimiter="\t"))
def rooms(raw):
    # DEV type4 schema2 uses the old BuildingPlan body, then lineage.
    assert raw[:2]==b"\2\0"
    off=34+96+24+48+4
    n=struct.unpack_from("<I",raw,off)[0];off+=4+84*n
    n=struct.unpack_from("<I",raw,off)[0];off+=4
    result={}
    for _ in range(n):
        k=raw[off:off+32].hex();result[k]=struct.unpack_from("<6q",raw,off+32);off+=80
    return result
def main(base,out):
    base,out=Path(base),Path(out);assert sha(base.read_bytes())==BASE
    z=zipfile.ZipFile(base)
    assert all(sha(z.read(k))==v for k,v in json.loads(z.read("SHA256SUMS.json")).items())
    assert z.read("city.json")== (out/"city.json").read_bytes()
    old={x["parcel"]:x for x in rows(z.read("buildings.tsv"))}
    new={x["parcel"]:x for x in rows((out/"buildings.tsv").read_bytes())}
    assert set(old)==set(new) and len(new)==63
    meta=json.loads((out/"context/development.json").read_text())
    assert meta["context_id"]!=json.loads(z.read("context/development.json"))["context_id"] and meta["canonical_world"] is False
    result={"context_id":meta["context_id"],"housing_geometry_unchanged":0,"functional_buildings":0,"room_graph_reachable":0,"door_portals_checked":0,"stair_portals_checked":0,"max_stair_waypoint_rise_cm":0,"advanced_stepped_industrial":0,"physical_route_accepted":False}
    plans={}
    for parcel,p in sorted(new.items()):
        root="buildings/"+parcel+"/";folder=out/root
        assert all(p[k]==old[parcel][k] for k in ("use","source_building","construction","state_event"))
        assert (folder/"brief.json").read_bytes()==z.read(root+"brief.json")
        raw=(folder/"plan.dev").read_bytes()
        room_bounds=rooms(raw)
        rr=rows((folder/"rooms.tsv").read_bytes())
        assert set(room_bounds)=={r["id"] for r in rr}
        pp=rows((folder/"portals.tsv").read_bytes())
        graph=collections.defaultdict(set)
        for q in pp:
            assert q["blocked"]=="false"
            graph[q["from"]].add(q["to"]);graph[q["to"]].add(q["from"])
            a,b=map(ast.literal_eval,(q["opening_min"],q["opening_max"]))
            if q["kind"]=="1":
                assert b[1]-a[1]>=200 and max(b[0]-a[0],b[2]-a[2])>=80
                result["door_portals_checked"]+=1
            if q["kind"]=="2":
                points=ast.literal_eval(q["waypoints_local_cm"])
                rise=max(abs(a[1]-b[1]) for a,b in zip(points,points[1:]))
                assert rise<=15
                result["stair_portals_checked"]+=1
                result["max_stair_waypoint_rise_cm"]=max(result["max_stair_waypoint_rise_cm"],rise)
        visited={"0"*64};todo=list(visited)
        while todo:
            for v in graph[todo.pop()]-visited:visited.add(v);todo.append(v)
        assert set(room_bounds)<=visited,(parcel,"unreachable graph rooms")
        result["room_graph_reachable"]+=len(rr)
        components=rows((folder/"components.tsv").read_bytes())
        if p["use"] in HOUSING:
            def shape(r):return sorted(tuple(x[k] for k in ("role","material","exterior","x0","y0","z0","x1","y1","z1")) for x in r)
            assert shape(components)==shape(rows(z.read(root+"components.tsv"))),(parcel,"housing changed")
            assert sorted(room_bounds.values())==sorted(rooms(z.read(root+"plan.dev")).values())
            def portal_shape(r):return sorted(tuple(x[k] for k in ("kind","blocked","opening_min","opening_max","waypoints_local_cm")) for x in r)
            assert portal_shape(pp)==portal_shape(rows(z.read(root+"portals.tsv")))
            result["housing_geometry_unchanged"]+=1
        else:
            assert {r["kind"] for r in rr}==FUNCTIONS[p["use"]]
            brief=json.loads((folder/"brief.json").read_bytes())
            program_area=sum((b[3]-b[0])*(b[5]-b[2]) for r in rr if r["kind"]!="circulation" for b in [room_bounds[r["id"]]])
            assert program_area>=brief["brief"]["capacity"]*brief["brief"]["min_unit_area_cm2"]
            if p["use"]=="workshop" and brief["brief"]["technology"]=="AdvancedFrame":
                roof={int(c["y0"]) for c in components if c["role"]=="4"}
                assert len(roof)==2,roof
                result["advanced_stepped_industrial"]+=1
            result["functional_buildings"]+=1
        # Exact descriptor compatible with A10's existing plan catalog fields.
        pack=(folder/"colliders.pack").read_bytes();offset=0;cols=[];meshes=[]
        for c in rows((folder/"colliders.tsv").read_bytes()):
            n=int(c["bytes"]);cols.append({"offset":offset,"length":n,"hash":c["hash"]});offset+=n
        assert offset==len(pack)
        for m in rows((folder/"meshes.tsv").read_bytes()):
            b=(folder/m["record"]).read_bytes()
            meshes.append({"file":m["record"],"part":m["part"],"hash":m["hash"],"length":len(b),"rawSha256":sha(b)})
        plans[parcel]={"parcel":parcel,"contextId":meta["context_id"],"sourceHash":p["source_hash"],"planLength":len(raw),"planSha256":sha(raw),"colliderLength":len(pack),"colliderSha256":sha(pack),"colliders":cols,"meshes":meshes}
    assert result["housing_geometry_unchanged"]==28 and result["functional_buildings"]==35 and result["advanced_stepped_industrial"]==1
    (out/"architecture-asset-index.json").write_text(json.dumps({"contextId":meta["context_id"],"plans":plans},sort_keys=True,separators=(",",":"))+"\n")
    (out/"functional-audit.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main(*sys.argv[1:])
