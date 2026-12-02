#!/usr/bin/env python3
"""Read-only causal transport handoff from exact A03 geometry.

Keep the accepted city/brief bytes untouched. Separate proposed planning
events from the existing 208 simulated events; no official WorldId or claim
of construction, train dynamics, or physical acceptance.
"""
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
    "transport": (15592806628, "7828eb490428df0687df3fde48c53a2a2ecad06b61e834bb1e862b04356e685e"),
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

def main(root, out):
    zips, counts = {}, {}
    for k in PINS:
        zips[k], counts[k] = archive(root,k)
    c,e,s,t,r = (zips[k] for k in PINS)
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
    trunk = mesh_union(load(t,"trunk-mesh.json"),known)
    roads = mesh_union(load(e,"road-surface.json"),known)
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
    length_mm=round(10*sum(math.hypot(a[0]-b[0],a[2]-b[2]) for a,b in zip(path,path[1:])))
    require(abs(length_mm-metrics["rail_length_mm"])<=2, "rail length")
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
                   "render_status":"A03 natural surface meshes only; trunk/local material union required to avoid coplanar overlap",
                   "physical_transport_accepted":False,"physical_foundation_solids_verified":0,
                   "residential_export_independent":True},
          "policy":"No retrospective edit or official event ID; separate epoch-5 proposal, not a claim of operation. Keep city/brief/context immutable. Never add duplicate natural collision or use this as a train simulation."}
    out.mkdir(parents=True,exist_ok=False)
    (out/"transport-history.json").write_bytes(canonical(data))
    (out/"city.json").write_bytes(raw)
    for name in ("transport.json","rail-mesh.json","trunk-mesh.json"):
        (out/name).write_bytes(t.read(name))
    for name in ("engineering.json","road-surface.json","parcel-support.json"):
        (out/name).write_bytes(e.read(name))
    (out/"selected-support.json").write_bytes(s.read("selected-support.json"))
    (out/"SHA256SUMS.json").write_bytes(canonical({p.name:sha(p.read_bytes()) for p in sorted(out.iterdir())}))
    print(json.dumps(data["audit"],indent=2))
if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
