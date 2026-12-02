"""Build the exact 37-entry AGC2 source index (never mesh data).

Inputs: producer #47 ZIP 15641783493 and its authentic native lot assignments.
Run: python tools/metro/export_agc2_cluster_index.py ZIP TSV > agc2-cluster-index.json
Output is compact key-sorted ASCII JSON, intentionally without a trailing newline.
Use --receipt for separate coverage and provenance details.
"""
import argparse
import hashlib
import sys
from pathlib import Path

from export_dev_causal_block import build_cluster, open_cluster
from export_dev_exteriors import canonical
from verify_seam_approaches import require

CLUSTER = "7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119"
TERRAIN = "b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896"
SOURCE_ID = "c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f"
ZIP_SUM = "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
ASSIGNMENT_SUM = "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"
DEN = 1000000
CHUNK_NUM = 10000*DEN
CLOSED_COVERAGE_CM = (-110000,40000,-70000,60000)
COVERAGE=tuple((x,z) for x in range(-11,-7) for z in range(4,6))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def entry(building):
    p=building["parcel_id"]
    d=building["decision"]
    volumes=building["raw_development_collision_solids"]
    require(d["parcel_id"]==p and d["purpose"] in ("housing","public","workshop")
            and building["a05_admission"] is None and building["a07_admission"] is None,
            "non-dev or inconsistent parcel input")
    require(volumes and all(item["xz_denominator"]==DEN for item in volumes),"missing exact prism coordinate frame")
    all_corners=[(x,z) for v in volumes for x,z in v["corners_xz_numerator_cm"]]
    xs,zs=zip(*all_corners)
    l,r,b,t=min(xs),max(xs),min(zs),max(zs)
    x0,z0,x1,z1=(v*DEN for v in CLOSED_COVERAGE_CM)
    require(x0<=l<r<=x1 and z0<=b<t<=z1,"prism leaves declared closed terrain coverage")
    return {"parcel_id":p,"raw_sha256":sha(canonical(building)),"decision_id":d["decision_id"],
            "purpose":d["purpose"],"solid_count":len(volumes),"bounds_xz_numerator_cm":[l,b,r,t]}


def make(raw, assignments):
    require(sha(raw)==ZIP_SUM and sha(assignments)==ASSIGNMENT_SUM,"unknown exact AGC2 source inputs")
    model=build_cluster(raw,assignments)
    require(model["content_sha256"]==CLUSTER and model["built_count"]==37
            and not model["physics_accepted"],"changed source cluster or inappropriate admission")
    parcels=sorted((entry(p) for p in model["buildings"]),key=lambda p:p["parcel_id"])
    require(len({x["parcel_id"] for x in parcels})==37,"duplicated cluster parcels")
    table={"schema":"STRATA_A07_AGC2_CLUSTER_SOURCE_V1","cluster_content_sha256":CLUSTER,
           "planning_context":model["planning_context"],"source_tile_sha256":model["source_tile_sha256"],
           "input_zip_sha256":ZIP_SUM,"assignment_sha256":ASSIGNMENT_SUM,
           "terrain_carrier_content_sha256":TERRAIN,"terrain_source_world_id":SOURCE_ID,"parcels":parcels}
    return table,model


def sidecar(index,model):
    per_parcel={}
    for b in model["buildings"]:
        tags=sorted({tri[3] for tri in b["triangles_with_material"]})
        per_parcel[b["parcel_id"]]=tags
    receipt={"schema":"STRATA_A07_AGC2_CLUSTER_SOURCE_RECEIPT_V1","index_sha256":sha(canonical(index)),
             "cluster_content_sha256":CLUSTER,"project":"Vasysik/strata",
             "scope":"hash-pinned development source index; not a signature, physics or browser acceptance",
             "source_artifact_id":15641783493,"source_artifact_sha256":ZIP_SUM,
             "native_assignment_sha256":ASSIGNMENT_SUM,
             "A03_source_revision":"abb22b4b014b0c7b4fa5cf1818a21738b3a61c8d",
             "A04_source_revision":"1ff6e77ad485a3d9fae6f1e2a154e15536ecf074",
             "A00_cluster_code_commit":"1f0e9f26f53feb6a2247e159d127bfc9a18c25a8",
             "source_seed_hex":bytes(range(32)).hex(),"region":[-1,0],"district":1,"load_radius_cm":11000,
             "terrain_carrier_content_sha256":TERRAIN,"terrain_source_world_id":SOURCE_ID,
             "closed_terrain_coverage_xz_cm":CLOSED_COVERAGE_CM,
             "closed_terrain_chunks":COVERAGE,"coordinate_denominator_per_cm":DEN,
             "parcel_bounds_order":"minX,minZ,maxX,maxZ, inclusive exact numerator; tile coverage freshly checked",
             "per_parcel_material_tags":per_parcel,
             "all_material_tags":sorted(set(tag for tags in per_parcel.values() for tag in tags)),
             "regenerate_cluster":"python3 tools/metro/export_dev_causal_block.py artifact.zip lot-assignments.tsv",
             "regenerate_index":"python3 tools/metro/export_agc2_cluster_index.py artifact.zip lot-assignments.tsv",
             "member_raw_digest_rule":"SHA-256 of exact canonical ASCII JSON parcel object (no trailing line feed)",
             "index_raw_digest_rule":"SHA-256 of exact canonical ASCII JSON index (no trailing line feed)"}
    return receipt


def verify_independent(raw, assignments, index):
    m,load,_=open_cluster(raw,assignments,11000)
    require(set(p["parcel_id"] for p in index["parcels"])<=set(m["indexed_lots"]),"off-source parcel proof")
    for item in index["parcels"]:
        original=load(item["parcel_id"])
        require(sha(canonical(original))==item["raw_sha256"],"independent single-site digest mismatch")
        sample=[(x,z) for v in original["raw_development_collision_solids"]
                 for x,z in v["corners_xz_numerator_cm"]]
        lx,lz,hx,hz=(min(x for x,_ in sample),min(z for _,z in sample),
                     max(x for x,_ in sample),max(z for _,z in sample))
        require([lx,lz,hx,hz]==item["bounds_xz_numerator_cm"] and
                len(original["raw_development_collision_solids"])==item["solid_count"] and
                original["decision"]["decision_id"]==item["decision_id"],"independent source geometry metadata mismatch")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("--receipt",action="store_true")
    args=p.parse_args()
    raw,ar=args.archive.read_bytes(),args.assignments.read_bytes()
    index,model=make(raw,ar)
    verify_independent(raw,ar,index)
    sys.stdout.buffer.write(canonical(sidecar(index,model) if args.receipt else index))
