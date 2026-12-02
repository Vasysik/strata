"""Produce source-only AGC2 ensemble index and separate exact coverage receipt.

Every parcel is independently regenerated on demand. No mesh/vertex/
collision arrays or claims of runtime acceptance appear in either output.
"""
import argparse
import hashlib
import sys
from pathlib import Path

from export_agc2_cluster_index import ASSIGNMENT_SUM, ZIP_SUM, COVERAGE, CHUNK_NUM, DEN, sha
from export_dev_exteriors import canonical
from export_dev_heavy_ensemble import build_ensemble, open_ensemble, OLD, INDEX
from export_dev_terrain_c1 import build as build_terrain, producer_hash
from verify_seam_approaches import require

ENSEMBLE="76734aac37c87b6f3a56d96c907fbb581a3850a9e26055889c32750d5e2638c6"
TERRAIN="b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896"
SOURCE_ID="c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f"
CIVIC="54f525de4898f770323e98795b75b32b5896bcd1b6aaecbfc36edf24c820c393"
SOURCE_TILE="8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7"
APRON_ROLES={"grounded-frontage-tread","frontage-bearing-tread"}


def bounds(solids):
    require(solids and all(s["xz_denominator"]==DEN for s in solids),"invalid rational source solids")
    xs,zs=zip(*(p for s in solids for p in s["corners_xz_numerator_cm"]))
    u,v,w,t=min(xs),min(zs),max(xs),max(zs)
    require(u<w and v<t,"empty geometry envelope")
    return [u,v,w,t]


def closed_chunks(box):
    a,b,c,d=box
    ilo,iz=a//CHUNK_NUM-int(a%CHUNK_NUM==0),b//CHUNK_NUM-int(b%CHUNK_NUM==0)
    return [[x,z] for x in range(ilo,c//CHUNK_NUM+1) for z in range(iz,d//CHUNK_NUM+1)]


def entry(raw,role,old):
    p=raw["parcel_id"]
    require(p==old["parcel_id"],"wrong authority parcel")
    solids=raw["raw_development_collision_solids"]
    envelope=bounds(solids)
    apron=[s for s in solids if s["role"] in APRON_ROLES]
    if role=="terraced-public-with-outdoor-access":
        require(raw["schema"]=="STRATA_A00_DEV_CIVIC_ACCESS_DRAFT_V1"
                and raw["content_sha256"]==CIVIC and "decision" not in raw
                and raw["original_raw_parcel_sha256"]==old["raw_sha256"],
                "civic payload was coerced or never sourced from prior public program")
        source=raw["source_tile_sha256"]
        result={"record_kind":"civic_access_draft_v1","decision_id":None,
                "civic_access_content_sha256":raw["content_sha256"],
                "prior_building_decision_id":old["decision_id"]}
    else:
        d=raw["decision"]
        source=d["source_nature_sha256"]
        require(d["parcel_id"]==p and d["purpose"]==old["purpose"],"building identity or purpose changed")
        result={"record_kind":"building_draft_v1","decision_id":d["decision_id"]}
    require(source==SOURCE_TILE,"unexpected source nature tile")
    result.update({
        "parcel_id":p,"raw_sha256":sha(canonical(raw)),"purpose":old["purpose"],
        "source_nature_tile_sha256":source,"solid_count":len(solids),
        "bounds_xz_numerator_cm":envelope,"required_closed_terrain_chunks":closed_chunks(envelope),
        "apron_solid_count":len(apron),
        "apron_bounds_xz_numerator_cm":bounds(apron) if apron else None,
    })
    return result


def make(zip_bytes,tsv,index_bytes,terrain_code):
    require(sha(zip_bytes)==ZIP_SUM and sha(tsv)==ASSIGNMENT_SUM and sha(index_bytes)==INDEX,
            "wrong exact AGC2 ensemble source lineage")
    terrain=build_terrain(zip_bytes,(-11,4,-8,5),terrain_code)
    require(terrain["content_sha256"]==TERRAIN and terrain["experimental_source_world_id"]==SOURCE_ID,
            "wrong exact dry source carrier")
    coverage={tuple(t["chunk"]):t["c1_record_hash"] for t in terrain["chunks"]}
    require(set(coverage)==set(COVERAGE),"unexpected certified closed terrain window")
    generated=build_ensemble(zip_bytes,tsv,index_bytes)
    require(generated["content_sha256"]==ENSEMBLE and len(generated["forms"])==37 and not generated["rejected"],
            "wrong exact massing source")
    meta,roster,old_building,load=open_ensemble(zip_bytes,tsv,index_bytes)
    rows=[]
    issues={}
    material_tags={}
    visual={}
    for p in sorted(roster):
        individual,role=load(p)
        packed=generated["forms"][p]
        require(packed["kind"]==role and canonical(individual)==canonical(packed["draft"]),
                "independent on-demand generator disagreement")
        row=entry(individual,role,roster[p])
        outside=sorted(set(map(tuple,row["required_closed_terrain_chunks"]))-set(coverage))
        if outside:
            issues[p]=outside
        rows.append(row)
        material_tags[p]=sorted({tri[3] for tri in individual["triangles_with_material"]})
        mechanism=individual.get("decision")
        if mechanism is None:
            baseline=old_building(p)
            require(sha(canonical(baseline))==individual["original_raw_parcel_sha256"],"inconsistent civic style provenance")
            mechanism=baseline["decision"]
        require(isinstance(mechanism["source_epoch"],int) and mechanism["purpose"]==row["purpose"],"incompatible visual source fields")
        visual[p]={"raw_sha256":row["raw_sha256"],"purpose":row["purpose"],"source_epoch":mechanism["source_epoch"],
                   "material_tags":material_tags[p],"typed_record":row["record_kind"]}
    index={
        "schema":"STRATA_A07_AGC2_ENSEMBLE_SOURCE_V1","ensemble_content_sha256":ENSEMBLE,
        "baseline_cluster_content_sha256":OLD,"baseline_source_index_sha256":INDEX,
        "planning_context":meta["planning_context"],"source_tile_sha256":SOURCE_TILE,
        "input_zip_sha256":ZIP_SUM,"assignment_sha256":ASSIGNMENT_SUM,
        "terrain_carrier_content_sha256":TERRAIN,"terrain_source_world_id":SOURCE_ID,
        "parcels":rows,
    }
    receipt={
        "schema":"STRATA_A07_AGC2_ENSEMBLE_SOURCE_RECEIPT_V1","index_sha256":sha(canonical(index)),
        "ensemble_content_sha256":ENSEMBLE,"input_zip_sha256":ZIP_SUM,
        "source_artifact_id":15641783493,"assignment_sha256":ASSIGNMENT_SUM,
        "source_seed_hex":bytes(range(32)).hex(),"source_nature_tile_sha256":SOURCE_TILE,
        "A03_source_revision":"abb22b4b014b0c7b4fa5cf1818a21738b3a61c8d",
        "A04_source_revision":"1ff6e77ad485a3d9fae6f1e2a154e15536ecf074",
        "ensemble_producer_commit":"d5f44b0486e136354f0ce4ed252230888651b18d",
        "region":[-1,0],"district":1,"nominal_load_radius_cm":11000,
        "terrain_carrier_content_sha256":TERRAIN,"terrain_source_world_id":SOURCE_ID,
        "closed_terrain_coverage_xz_cm":[-110000,40000,-70000,60000],
        "closed_terrain_certificates":[{"chunk":k,"c1_record_hash":v} for k,v in sorted(coverage.items())],
        "coverage_is_complete_for_exact_generated_solids":not issues,
        "outside_current_terrain_by_parcel":issues,
        "bounds_units":"inclusive exact xz cm numerator / 1000000; includes own street aprons, treads, and supports",
        "visual_source_per_parcel":visual,
        "material_tags":sorted(set(tag for tags in material_tags.values() for tag in tags)),
        "ordinary_raw_schema":"regular decision object with source assignment and actual decision ID",
        "civic_raw_schema":"unaltered walked draft; no decision block; source authority is exact civic digest + prior building hash",
        "scope":"hash commitments to source geometry, independently checked, not runtime acceptance or a signature",
        "regenerate_target":"python3 tools/metro/export_dev_heavy_ensemble.py ZIP TSV --parcel PARCEL_ID",
        "regenerate_index":"python3 tools/metro/export_agc2_ensemble_index.py ZIP TSV",
    }
    return index,receipt


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("--source-index",type=Path,default=Path(__file__).with_name("agc2-cluster-index.json"))
    p.add_argument("--receipt",action="store_true")
    args=p.parse_args()
    index,proof=make(args.archive.read_bytes(),args.assignments.read_bytes(),
                     args.source_index.read_bytes(),producer_hash(Path(__file__).parent))
    sys.stdout.buffer.write(canonical(proof if args.receipt else index))
