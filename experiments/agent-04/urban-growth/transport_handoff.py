#!/usr/bin/env python3
"""Read-only causal transport handoff from exact A03 geometry.

Keep the accepted city/brief bytes untouched. Separate proposed planning
events from the existing 208 simulated events; no official WorldId or claim
of construction, train dynamics, or physical acceptance.
"""
import csv
import io
import struct
import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

PINS = {
    "city": (15593211974, "8718b71d9c4ba61a8acf97e22dd858bfb4a4109fec8dfb07e64b84ac02e6850e"),
    "engineering": (15558679532, "80ce7dc1814d9e8b50a51c29c3af348044d0f752856f0b28165bf0e48be6deea"),
    "selected": (15558808538, "ff644add642743efa757fd1a45de2e614e45401d0ebc04cb5eeb6e59146933a2"),
    "transport_old": (15592806628, "7828eb490428df0687df3fde48c53a2a2ecad06b61e834bb1e862b04356e685e"),
    "transport": (15593456144, "d996b5ab07e1d04f483adafe52036c6bd0e9f89c3f97595f7a8c1099637f36ad"),
    "geometry": (15591599822, "f87392f3143797d47b139d4be0f0379b442069841931e5e74890743430110a8c"),
    "runtime": (15556991807, "ec820a1597d852de4be6ca26aa376c034f0cc35a7aab00d49cf2ea2d443f17d2"),
}
CITY = "d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(v):
    return (json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def archive(root, name):
    p = root / (name + ".zip")
    require(sha(p.read_bytes()) == PINS[name][1], "archive " + name)
    z = zipfile.ZipFile(p)
    require(len(z.namelist()) == len(set(z.namelist())), "duplicate archive name")
    if "SHA256SUMS.json" in z.namelist():
        sums = json.loads(z.read("SHA256SUMS.json"))
    else:
        sums = {p.removeprefix("./"): h for h,p in
                (line.split(maxsplit=1) for line in z.read("SHA256SUMS").decode().splitlines())}
    for p,h in sums.items():
        require(sha(z.read(p)) == h, name + " " + p)
    return z, len(sums)

def load(z, name):
    return json.loads(z.read(name))

def mesh_union(mesh, known_hashes):
    # Independent planimetric check of *emitted* triangles, not a generator.
    # A03 owns exact rational source clipping. GEOS uses float64 for this
    # secondary spatial audit, with a conservative centimetre margin.
    if "vertices_rational_cm" in mesh:
        v = [(x/xd,z/zd) for x,xd,y,yd,z,zd in mesh["vertices_rational_cm"]]
    else:
        v = [(x,z) for x,y,z in mesh["vertices_x_y1000_z_cm"]]
    require(set(mesh["source_tile_hashes"]) <= known_hashes, "unknown source tile")
    faces = []
    for f in mesh["faces"]:
        require(f["tile_hash"] in known_hashes, "unknown face tile")
        require(len(f["v"]) == 3 and len(set(f["v"])) == 3, "bad face indices")
        p = Polygon([v[i] for i in f["v"]])
        require(p.is_valid and p.area > 0, "degenerate projected face")
        faces.append(p)
    geom = unary_union(faces)
    require(geom.is_valid and not geom.is_empty, "bad mesh projection")
    area_sum = sum(p.area for p in faces)
    require(abs(geom.area-area_sum) < max(0.01,area_sum*1e-10), "overlapping source mesh faces")
    return geom

def check_buildings(z,city_archive,support_archive,city):
    require(z.read("city.json")==city_archive.read("city.json"),"geometry city digest")
    require(z.read("selected-support.json")==support_archive.read("selected-support.json"),"geometry support digest")
    meta=load(z,"context/development.json")
    ctx=meta["context_id"]
    require(ctx=="23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70" and meta["canonical_world"] is False,"actual development context")
    require(meta["source_city_sha256"]==CITY and meta["source_world"]==WORLD and sha(z.read("grammar.txt"))==meta["grammar_receipt_sha256"],"geometry provenance")
    descriptor=z.read("context/context.bin")
    require(descriptor[:8]==b"STRDEV01" and len(descriptor)==232 and descriptor[8:168]==z.read("source-manifest.bin") and descriptor[168:200].hex()==CITY and descriptor[200:].hex()==meta["grammar_receipt_sha256"],"actual context descriptor")
    require(sha(b"STRATA/world/C1\0"+z.read("context/dev-manifest.bin"))==ctx,"development manifest context")
    require(sha(b"STRATA/world/C1\0"+z.read("source-manifest.bin"))==WORLD,"natural manifest context")
    review={q["parcel"]:q for q in load(support_archive,"review.json")["lots"]}
    support={q["parcel"]:q for q in load(support_archive,"selected-support.json")}
    lots={l["id"]:l for t in city["frames"][-1]["towns"] for l in t["lots"]}
    def rows(name):
        return list(csv.DictReader(io.StringIO(z.read(name).decode()),delimiter="\t"))
    def digest(kind,b):
        return sha(b"STRATA/record/DEV-CITY-v1\0"+struct.pack("<H",kind)+b)
    def translated(b,o):
        return tuple(v+o[i%3] for i,v in enumerate(b))
    result=[]
    index=rows("buildings.tsv")
    require(len(index)==63 and {r["parcel"] for r in index}==set(lots),"building coverage")
    for row in sorted(index,key=lambda q:q["parcel"]):
        pid=row["parcel"];l=lots[pid];rr=review[pid];p="buildings/"+pid
        plan=z.read(p+"/plan.dev")
        require(plan[:2]==b"\2\0" and plan[2:34].hex()==ctx and digest(4,plan)==row["source_hash"],"plan bytes")
        require(plan[34:66].hex()==row["building_id"] and plan[66:98].hex()==pid and plan[98:130].hex()==l["construction"],"plan source IDs")
        require(row["source_building"]==l["building"] and row["state_event"]==l["state_event"] and sha(z.read(p+"/brief.json"))==l["construction_brief_sha256"],"causal source bytes")
        origin=struct.unpack_from("<3q",plan,130);n=struct.unpack_from("<I",plan,206)[0]
        require(n==int(row["components"]) and 210+n*84<=len(plan),"component count")
        cs={}
        for i in range(n):
            off=210+i*84;cid=plan[off:off+32].hex()
            role,mat,*b=struct.unpack_from("<HH6q",plan,off+32)
            require(cid not in cs,"duplicate component")
            cs[cid]=(role,mat,translated(b,origin))
        tab=rows(p+"/components.tsv")
        require(len(tab)==n and {c["id"] for c in tab}==set(cs),"component table coverage")
        for c in tab:
            require(cs[c["id"]]==(int(c["role"]),int(c["material"]),tuple(int(c[k]) for k in ("x0","y0","z0","x1","y1","z1"))),"component table mismatch")
        raw=z.read(p+"/colliders.pack");offset=0;seen=set()
        for c in rows(p+"/colliders.tsv"):
            length=int(c["bytes"]);v=raw[offset:offset+length];offset+=length
            require(len(v)==207 and v[:2]==b"\2\0" and v[2:34].hex()==ctx and digest(7,v)==c["hash"],"collider bytes")
            require(v[34:66].hex()==c["id"] and v[66:98].hex()==c["component"] and v[98:130].hex()==row["source_hash"],"collider source")
            o=struct.unpack_from("<3q",v,130)
            require(v[154]==0 and struct.unpack_from("<I",v,203)[0]==0,"collider shape")
            require(translated(struct.unpack_from("<6q",v,155),o)==cs[c["component"]][2] and c["component"] not in seen,"collider/component mismatch")
            seen.add(c["component"])
        require(offset==len(raw) and seen==set(cs),"collider coverage")
        floor=l["foundation_floor_request_cm"];lo=rr["support_min_y1000_cm"];hi=rr["support_max_y1000_cm"]
        foot=[(cid,b) for cid,(role,mat,b) in cs.items() if role==6 and b[1]*1000<=lo and b[4]<=floor]
        require(len(foot)==1,"actual footing count")
        cid,b=foot[0]
        require([b[0],b[2],b[3],b[5]]==rr["footprint_cm"] and floor*1000>=hi,"actual foundation support")
        prev=l["entrance_cm"][1];steps=[]
        for st,nat in zip(rows(p+"/steps.tsv"),support[pid]["source_step_formula_audit"],strict=True):
            rect=[int(st[k]) for k in ("x0","z0","x1","z1")];top=int(st["top"])
            matches=[(k,v) for k,(role,mat,v) in cs.items() if [v[0],v[2],v[3],v[5]]==rect and v[4]==top]
            require(rect==nat["bounds_cm"] and top*1000>=nat["max_natural_y1000_cm"] and 0<=top-prev<=10 and len(matches)==1,"actual step support")
            require(matches[0][1][1]*1000<=nat["min_natural_y1000_cm"],"step bottom floating")
            steps.append({"component":matches[0][0],"top_cm":top,"rise_cm":top-prev,"clearance_y1000_cm":top*1000-nat["max_natural_y1000_cm"]})
            prev=top
        require(prev==floor,"actual final step")
        result.append({"parcel":pid,"building":l["building"],"footing_component":cid,
                       "footing_bottom_embed_y1000_cm":lo-b[1]*1000,"floor_clearance_y1000_cm":floor*1000-hi,
                       "steps":steps,"components_and_colliders":n})
    summary={"foundations":len(result),"components_and_colliders":sum(q["components_and_colliders"] for q in result),
             "steps":sum(len(q["steps"]) for q in result),"max_riser_cm":max(v["rise_cm"] for q in result for v in q["steps"]),
             "min_foundation_embed_y1000_cm":min(q["footing_bottom_embed_y1000_cm"] for q in result),
             "min_floor_clearance_y1000_cm":min(q["floor_clearance_y1000_cm"] for q in result),
             "min_step_clearance_y1000_cm":min(v["clearance_y1000_cm"] for q in result for v in q["steps"])}
    require(summary["foundations"]==63 and summary["components_and_colliders"]==19931 and summary["steps"]==184,"actual geometry coverage")
    return {"schema":"a04-independent-actual-support-review-v1","canonical_world":False,
            "context_id":ctx,"source_city_sha256":CITY,"geometry_artifact":PINS["geometry"][0],
            "geometry_zip_sha256":PINS["geometry"][1],"summary":summary,"lots":result,
            "scope":"Actual binary plan/collider AABBs and exact A03 support/step envelopes; no full route or structural certification. Stairwell openings require route tests."}

def main(root, out):
    zips, counts = {}, {}
    for k in PINS:
        zips[k], counts[k] = archive(root,k)
    c,e,s,t,r = (zips[k] for k in ("city","engineering","selected","transport","runtime"))
    raw = c.read("city.json")
    require(sha(raw)==CITY and c.read("choose-fmt.log")==b"" and c.read("designs.tsv")==c.read("repeat.tsv"), "strict city")
    city = json.loads(raw)
    old = load(s,"review.json")
    eng = load(e,"engineering.json")
    transport = load(t,"transport.json")
    metrics = transport["summary"]
    require(transport["context"]["design_city_sha256"]==CITY and transport["context"]["source_world"]==WORLD, "transport provenance")
    require(transport["context"]["source_engineering_zip_sha256"]==PINS["engineering"][1] and transport["context"]["source_design_review_zip_sha256"]==PINS["selected"][1] and transport["context"]["source_runtime_zip_sha256"]==PINS["runtime"][1], "engineering provenance")
    require(old["context"]["design_city_sha256"]==CITY and city["canonical_world"] is False, "city provenance")
    require(transport["original_trunk_cm"]==city["trunk_cm"] and transport["original_rail_cm"]==city["rail_cm"], "source routes changed")
    require(transport["original_retained_rail_cm"]==city["rail_proposal"]["retained_rail_cm"], "retained route mismatch")
    trunk_old = LineString(city["trunk_cm"])
    rail_old = LineString(transport["original_retained_rail_cm"])
    old_overlap = trunk_old.intersection(rail_old).length
    require(old_overlap==525000 and metrics["source_overlap_segments"]==21, "old conflict not reproduced")
    cat = load(r,"catalog.json")
    require(cat["world"]==WORLD, "terrain context")
    known={h for layer,x,z,h,_ in cat["tiles"] if layer==0}
    require(len(known)==3200, "natural tile inventory")
    mesh = load(t,"rail-mesh.json")
    bed = mesh_union(mesh["bed"],known)
    heads = {k:mesh_union(mesh[k],known) for k in ("left_railhead","right_railhead")}
    previous=zips["transport_old"]
    require(previous.read("rail-mesh.json")==t.read("rail-mesh.json"),"rail geometry changed in road union repair")
    trunk = mesh_union(load(previous,"trunk-mesh.json"),known)
    roads = mesh_union(load(e,"road-surface.json"),known)
    road_union=mesh_union(load(t,"road-union.json"),known)
    require(road_union.symmetric_difference(trunk.union(roads)).area<0.01,"road union changed source coverage")
    require(len(load(t,"road-union.json")["faces"])==7164,"road union mesh count")
    lots = [l for f in city["frames"][-1]["towns"] for l in f["lots"]]
    require(len(lots)==63 and len({l["id"] for l in lots})==63 and len(city["events"])==208, "source history coverage")
    parcels = unary_union([box(*l["footprint_cm"]) for l in lots])
    gaps = {k:math.floor(bed.distance(g)) for k,g in [("trunk",trunk),("local_streets",roads),("parcels",parcels)]}
    require(min(gaps.values())>800, "rail reservation clearance")
    require(all(v.difference(bed).area<0.01 for v in heads.values()), "railhead outside bed")
    require(not heads["left_railhead"].intersects(heads["right_railhead"]), "railhead conflict")
    require(all(metrics[k]==0 for k in ("candidate_trunk_rail_conflicts","candidate_local_street_conflicts","candidate_parcel_conflicts","candidate_coarse_wet_conflicts","natural_grade_changes")), "A03 geometry gate")
    require(metrics["physical_transport_accepted"] is False, "no physical transport acceptance")
    path=transport["candidate_rail_x_y1000_z_cm"]
    require(len(path)==634 and all(p!=q for p,q in zip(path,path[1:])), "rail path")
    length_mm=sum(math.isqrt(100*((a[0]-b[0])**2+(a[2]-b[2])**2)) for a,b in zip(path,path[1:]))
    require(length_mm==metrics["rail_length_mm"], "rail length")
    terminals=[]
    for term in transport["terminals"]:
        p=term["approach_cm"]
        a=mesh_union(term["approach_mesh"],known)
        b=mesh_union(term["platform_mesh"],known)
        require(p[0]==term["trunk_attachment_cm"],"terminal attachment")
        require(trunk.covers(Point(p[0][::2])) and b.covers(Point(p[-1][::2])),"terminal access")
        require(a.intersection(bed).area<0.01 and b.intersection(bed).area<0.01,"terminal intrudes into rail")
        require(b.distance(bed)<0.01 and a.distance(b)<0.01,"terminal disconnected")
        require(a.distance(parcels)>0 and b.distance(parcels)>0,"terminal parcel conflict")
        terminals.append({"name":term["name"],"old_transfer_node_cm":term["old_transfer_node_cm"],
            "rail_end_cm":term["rail_end_cm"],"trunk_attachment_cm":p[0],
            "approach_end_cm":p[-1],"approach_points":len(p),
            "approach_mesh_sha256":sha(canonical(term["approach_mesh"])),
            "platform_mesh_sha256":sha(canonical(term["platform_mesh"])),
            "status":"ground-level geometric proposal; boarding and collision not verified"})
    require(len(terminals)==2 and len({q["name"] for q in terminals})==2,"terminal coverage")
    overlap_m2=round(trunk.intersection(roads).area/10000,3)
    require(overlap_m2==4032 and metrics["shared_trunk_local_area_cm2"]==40320000,"road shared area")
    actual_support=check_buildings(zips["geometry"],c,s,city)
    # Proposed causal extension: original rail demand and later growth remain
    # the factual predecessors. Events are noncanonical planning records.
    parents=sorted(v["id"] for v in city["events"] if v["kind"] in ("rail-market","growth"))
    require(len(parents)==4, "causal parent coverage")
    transport_sha=sha(t.read("transport.json"))
    records=[]
    def record(kind, predecessors, evidence):
        body={"kind":kind,"proposed_epoch":5,"status":"DESIGNED_NOT_BUILT",
              "source_city_sha256":CITY,"transport_sha256":transport_sha,
              "predecessors":sorted(predecessors),"evidence":evidence}
        body["id"]=sha(b"STRATA/a04-transport-planning/v1\0"+canonical(body))
        records.append(body)
        return body["id"]
    diagnosis=record("transport-conflict-diagnosed",parents,{"shared_segments":21,"shared_length_cm":525000,"local_rail_conflict_streets":19,"cause":"urban frontage demand and independent road/rail right-of-way conflict"})
    move=record("terminal-relocation-designed",[diagnosis],{"retained_original_rail_cm":transport["original_retained_rail_cm"],"terminals":terminals,"cause":"preserve existing lots and street access; move rail out of district"})
    record("separate-interregional-corridor-designed",[move],{"signed_offset_cm":metrics["signed_offset_cm"],"rail_length_mm":length_mm,"minimum_projected_mesh_gap_cm":gaps,"geometry_artifact":PINS["transport"][0],"cause":"retain cross-region rail market access without shared trunk or wet-corridor conflict"})
    data={"schema":"strata-a04-transport-planning-development-v1","canonical_world":False,
          "source_world":WORLD,"source_city_sha256":CITY,"source_archives":PINS,"verified_receipt_entries":counts,
          "source_history_event_count":208,"source_lot_count":63,"source_city_unchanged":True,
          "transport_json_sha256":transport_sha,"transport_events":records,
          "audit":{"original_overlap_cm":int(old_overlap),"new_mesh_clearance_cm_floor":gaps,
                   "rail_length_mm":length_mm,"rail_points":len(path),"terminal_count":len(terminals),
                   "trunk_local_material_overlap_m2":overlap_m2,
                   "road_union_sha256":sha(t.read("road-union.json")),
                   "road_union_triangles":7164,"render_status":"A03 exact shared road material union, no duplicated coplanar trunk/local coverage; natural collision only",
                   "physical_transport_accepted":False,"physical_foundation_solids_verified":63,
                   "actual_support":actual_support["summary"],
                   "residential_export_independent":True},
          "policy":"No retrospective edit or official event ID; separate epoch-5 proposal, not a claim of operation. Keep city/brief/context immutable. Never add duplicate natural collision or use this as a train simulation."}
    out.mkdir(parents=True,exist_ok=False)
    (out/"transport-history.json").write_bytes(canonical(data))
    (out/"city.json").write_bytes(raw)
    for name in ("transport.json","rail-mesh.json","road-union.json"):
        (out/name).write_bytes(t.read(name))
    for name in ("engineering.json","road-surface.json","parcel-support.json"):
        (out/name).write_bytes(e.read(name))
    (out/"selected-support.json").write_bytes(s.read("selected-support.json"))
    (out/"actual-support-receipt.json").write_bytes(canonical(actual_support))
    (out/"SHA256SUMS.json").write_bytes(canonical({p.name:sha(p.read_bytes()) for p in sorted(out.iterdir())}))
    print(json.dumps(data["audit"],indent=2))
if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
