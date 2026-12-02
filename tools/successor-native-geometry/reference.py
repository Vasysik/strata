"""Regenerate exact test-only witnesses. Worker/staged web receives source.json, never expected-*.json."""
import argparse
import hashlib
from pathlib import Path
import sys

p=argparse.ArgumentParser(description=__doc__)
for arg in ('geometry','archive','assignments','output'):
    p.add_argument(arg,type=Path)
a=p.parse_args()
sys.path.insert(0,str(a.geometry.resolve()/'tools/metro'))
from export_dev_source_fixture import fixture
from export_dev_exteriors import canonical,open_region

raw,tsv=a.archive.read_bytes(),a.assignments.read_bytes()
source=fixture(raw,tsv)
payload=canonical(source)
assert hashlib.sha256(payload).hexdigest()=="b27621a8729150c10158592d38538053a080cb30a032194da7fab1f56cec7818"
assert not any(k in payload for k in (b'"positions_xzy_cm":',b'"triangles_with_material":',b'"raw_development_collision_solids":'))
a.output.mkdir(parents=True,exist_ok=True)
(a.output/"source.json").write_bytes(payload)
load=open_region(raw,tsv,(-1,0),1,18000)
for i,item in enumerate(source["parcels"]):
    model=load(item["intake"]["parcel_id"])
    old={k:model[k] for k in ("parcel_id","positions_xzy_cm","triangles_with_material")}
    old["recipe"]={k:model["decision"][k] for k in ("sill_cm","levels","wall_height_cm","natural_footprint_extrema_cm","grammar")}
    (a.output/f"expected-{i}.json").write_bytes(canonical(old))
