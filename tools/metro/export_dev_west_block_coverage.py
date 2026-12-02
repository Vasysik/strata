"""Source-complete western block ledger; three exact on-demand facade variants."""
import argparse
from collections import Counter
import hashlib
import importlib
import io
import json
from pathlib import Path
import sys
import zipfile

from export_dev_causal_block import open_cluster
from export_dev_exteriors import canonical, digest
from export_dev_facade_relief import Frame, model as relief, sha
from export_dev_heavy_ensemble import open_ensemble
from verify_seam_approaches import require
from verify_seam_profile import Tile

SCHEMA="STRATA_A00_DEV_WEST_BLOCK_COVERAGE_V1"
INDEX="188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3"
HISTORIC_CODE="06516615d7aaa81af5226eacda7bdfe433331d2014db7877a4b2009c08cce6a8"
HISTORIC={
    "08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3":"319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32",
    "b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f":"6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402",
    "736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641":"9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89",
}
HEAVY="6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f"
CIVIC="4222fff6559427a60d6bcbad726c880cb27f2edbae7ef89abcd055ca4210a096"
HEAVY_INTERIOR="be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2"


def src_sha(raw):
    return hashlib.sha256(raw).hexdigest()


def palette(base,house):
    q=relief(base,house)
    f=Frame(base,house)
    if f.levels==3 and f.W<1250:
        return q  # leave exact 08da visual atom unchanged
    # Distinct weather/paint treatment by measured envelope proportions.
    # This is material variation, not a purported historical color recipe.
    if f.D>=900:
        suffix="warm-muted"
    else:
        suffix="cool-grey-green"
    tones={k:k+"-"+suffix for k in ("painted-timber-jamb","painted-timber-lintel","sloped-sill-metal-front")}
    q["palette_feature"]={"basis":"measured depth threshold, not a parcel override or historical color",
                          "shape_width_cm":str(f.W),"shape_depth_cm":str(f.D),"variant":suffix}
    q["triangles_with_material"]=[(*t[:3],tones.get(t[3],t[3])) for t in q["triangles_with_material"]]
    q["materials"]={tones.get(k,k):v for k,v in q["materials"].items()}
    q["content_sha256"]=digest(b"STRATA/a00-facade-relief/dev1",
                               {k:v for k,v in q.items() if k!="content_sha256"})
    return q


def historic_model(historic_root):
    program=historic_root/"export_dev_historic_houses.py"
    require(src_sha(program.read_bytes())==HISTORIC_CODE,"wrong authored interior producer")
    sys.path.insert(0,str(historic_root))
    try:
        return importlib.import_module("export_dev_historic_houses").model
    finally:
        sys.path.pop(0)


def load_facade(raw,tsv,cohort,historic_root,parcel):
    require(parcel in HISTORIC,"facade relief has no independently modeled exact clearance input for this parcel")
    _,_,_,load=open_ensemble(raw,tsv,cohort)
    _,_,sites=open_cluster(raw,tsv)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        tile=Tile(z.read("-1_0/nature.bin"),z.read("-1_0/metro.tsv").decode().splitlines()[0].split("\t"))
    base,kind=load(parcel)
    require(kind=="longitudinal-panel-with-open-rear","not an exact walkup source variant")
    layout=historic_model(historic_root)(sites[parcel],base,tile)
    require(sha(layout)==HISTORIC[parcel],"wrong exact modeled interior")
    return layout,palette(base,layout)


def build(raw,tsv,cohort,ensemble_index,historic_root):
    require(src_sha(ensemble_index)==INDEX,"wrong west source roster")
    pins=json.loads(ensemble_index)
    _,_,_,load=open_ensemble(raw,tsv,cohort)
    rows=[]
    from export_dev_heavy_apartments import build as heavy
    heavy_plan=heavy(raw,tsv,cohort)
    require(sha(heavy_plan)==HEAVY_INTERIOR,"wrong traced heavy apartment overlay")
    events={r[2]:r for line in tsv.decode().splitlines()[1:] if (r:=line.split("\t"))}
    for ref in pins["parcels"]:
        p=ref["parcel_id"]
        shape,kind=load(p)
        require(sha(shape)==ref["raw_sha256"],"foreign source shell in west roster")
        row={"parcel_id":p,"purpose":ref["purpose"],"source_form":kind,"shell_sha256":ref["raw_sha256"],
             "shell":"generated_actual_source","facade_relief":"not_in_this_prototype_set",
             "interior":"source_shell_only","doors":"not_verified","approach":"source_attachment_only",
             "vertical_paths":"not_verified","interactable":"not_verified",
             "controller_entry_proved_in_separate_variant":False,
             "browser_interaction_proved_in_separate_variant":False,
             "inclusion_in_current_browser_binary":"not_evaluated_by_source_ledger",
             "occupancy":"not_observed_or_simulated",
             "history":{"actual_assignment_id":events[p][1],"observed_epoch":int(events[p][6]),
                        "raw_assigned_capacity":int(events[p][11]),
                        "meaning":"observed native allocation; not a historical building/occupancy event"}}
        if p in HISTORIC:
            layout,skin=load_facade(raw,tsv,cohort,historic_root,p)
            row.update(interior="modeled_dwellings",modeled_layout=layout["mode"],
                       layout_raw_sha256=sha(layout),regenerated_facade_sha256=sha(skin),
                       facade_relief="source_validated_visual_candidate_separate",
                       facade_aperture_count=len(skin["window_openings"]),
                       facade_measurements={"levels":layout["floors"],"source_width_depth_cm":layout["source_width_depth_cm"],
                                            "material_atom_counts":skin["materials"]},
                       door_model_count=len(layout["doors"]),doors="exact_geometry_state_only",
                       approach="modeled_geometry_only",vertical_paths="modeled_geometry_only")
            if p.startswith("08da"):
                row.update(doors="outside_leaf_in_separate_HEN3_browser_proof",
                           approach="street_to_exact_layout_in_HEN3_browser_proof",
                           vertical_paths="upper_kitchen_route_in_HEN3_browser_proof",
                           interactable="specific_exterior_leaf_in_HEN3_proof",
                           controller_entry_proved_in_separate_variant=True,
                           browser_interaction_proved_in_separate_variant=True,
                           evidence_scope="existing exact HEN3 variant; not proof for new visual candidate")
        elif p==HEAVY:
            row.update(interior="modeled_dwellings",layout_raw_sha256=sha(heavy_plan),
                       door_model_count=len(heavy_plan["portals"]),doors="one_matched_leaf_in_AGD5_browser_proof",
                       approach="existing_6fed_exact_street_and_A07_core_proof",
                       vertical_paths="exact_8_level_structural_stairs_A07_and_selected_room_routes",
                       interactable="one_matched_leaf_in_AGD5_browser_proof",
                       controller_entry_proved_in_separate_variant=True,
                       browser_interaction_proved_in_separate_variant=True,
                       evidence_scope="separate AGD5 tile proof; not every apartment or door independently walked")
        elif p==CIVIC:
            row.update(interior="modeled_public_halls_not_dwellings",layout_raw_sha256=ref["raw_sha256"],
                       approach="actual_native_WASM_ground_to_lower_hall_proof",
                       vertical_paths="actual_native_WASM_29.16m_two_hall_proof",
                       controller_entry_proved_in_separate_variant=True,
                       evidence_scope="exact civic source only; no verified general public occupancy or interactions")
        rows.append(row)
    require(len(rows)==37 and len({r["parcel_id"] for r in rows})==37,"incomplete source roster")
    cold=[r["parcel_id"] for r in rows if r["interior"]=="source_shell_only"]
    source_overlays=[r["parcel_id"] for r in rows if r["interior"]!="source_shell_only"]
    out={"schema":SCHEMA,"planning_context":pins["planning_context"],"ensemble_index_raw_sha256":INDEX,
         "summary":{"source_generated_parcels":len(rows),"modeled_interiors":len(source_overlays),
                    "modeled_dwellings":sum(r["interior"]=="modeled_dwellings" for r in rows),
                    "modeled_public_hall_parcels":sum(r["interior"]=="modeled_public_halls_not_dwellings" for r in rows),"cold_shells_without_interior":len(cold),
                    "new_source_facade_candidates":sum(r["facade_relief"]!="not_in_this_prototype_set" for r in rows),
                    "separate_exact_controller_entry_witness_parcels":sum(r["controller_entry_proved_in_separate_variant"] for r in rows),
                    "separate_browser_interaction_witness_parcels":sum(r["browser_interaction_proved_in_separate_variant"] for r in rows),
                    "occupancy_supported_parcels":sum(r["occupancy"]!="not_observed_or_simulated" for r in rows)},
         "modeled_interior_parcels":source_overlays,"cold_shell_parcels":cold,"parcels":rows,
         "scope":"observed geometry and exact prior proof scopes; not current browser inclusion, a universally traversable block, or occupied dwellings"}
    out["content_sha256"]=digest(b"STRATA/a00-west-block-coverage/v1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","cohort","ensemble_index","historic_source"):
        p.add_argument(n,type=Path)
    p.add_argument("--facade-parcel")
    a=p.parse_args()
    args=(a.archive.read_bytes(),a.assignments.read_bytes(),a.cohort.read_bytes())
    value=load_facade(*args,a.historic_source,a.facade_parcel)[1] if a.facade_parcel else (
        build(*args,a.ensemble_index.read_bytes(),a.historic_source))
    print(canonical(value).decode())
