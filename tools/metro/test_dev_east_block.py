"""Real east assignment, C1, and on-demand mixed geometry regression."""
import hashlib
from pathlib import Path
import random
import sys
from unittest.mock import patch

import export_dev_east_block as east
from export_dev_terrain_c1 import canonical, producer_hash

WEST_ASSIGNMENTS = "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"


def expect_reject(fn, text):
    try:
        fn()
    except ValueError as e:
        assert text in str(e)
    else:
        raise AssertionError(f"did not reject: {text}")


def run(raw, tsv, west, code):
    # Metadata and index selection must not pre-generate architecture.
    with patch.object(east,"generate",side_effect=AssertionError("eager housing/workshop")), \
         patch.object(east,"model_public",side_effect=AssertionError("eager public")):
        block=east.EastBlock(raw,tsv,code)
    out=block.cohort()
    assert out["native_assignments_verified"]==344
    assert out["terrain_rect_chunks"]==(4,2,6,3) and len(block.terrain["chunks"])==6
    assert block.terrain["content_sha256"]=="ac4ae995b348df671698631fd805aca31ec7a3b8620e579a616e521ab8448ebd"
    assert len(out["source_street_component_ids"])==31
    assert len(out["indexed_parcels"])==28 and out["built_count"]==13 and len(out["rejects"])==15
    assert out["stats"]["purpose"]=={"housing":5,"workshop":7,"public":1}
    assert out["stats"]["triangles"]==4030 and out["stats"]["raw_solids"]==1419
    assert out["content_sha256"]=="fdf1e92c522a3c44886e93d5e8e69b17ebc3f94d0688479155e1c4fbc8388b3e"
    assert not out["cross_region_link_admitted"] and not out["a07_admitted"]
    ids=sorted(out["drafts"])
    random.Random(47).shuffle(ids)
    cold=east.EastBlock(raw,tsv,code)
    for parcel in ids:
        witness=cold.load(parcel)
        assert canonical(witness)==canonical(out["drafts"][parcel])
        assert witness["decision"]["assignment_id"]==cold.events[parcel][1]
        assert witness["decision"]["source_nature_sha256"]==cold.meta["nature_sha256"]
        assert cold.sites[parcel]["street_id"] in out["source_street_component_ids"]
    civic=next(v["decision"] for v in out["drafts"].values() if v["decision"]["purpose"]=="public")
    a,b=civic["source_terraces"]
    assert a["sill_cm"]-b["sill_cm"]==68 and not a["passage_to_other_terrace_accepted"]
    expect_reject(lambda:cold.load(next(iter(out["rejects"]))),"no exact dry natural footprint")
    expect_reject(lambda:cold.load("0"*64),"not in")
    expect_reject(lambda:east.EastBlock(raw,tsv[:-1]+bytes([tsv[-1]^1]),code),"untrusted")
    assert hashlib.sha256(west).hexdigest()==WEST_ASSIGNMENTS
    expect_reject(lambda:east.EastBlock(raw,west,code),"untrusted")
    print("13 generated east parcels, 31 connected source streets, 6 C1 tiles; exact shuffled lazy parity")


if __name__=="__main__":
    run(*(Path(p).read_bytes() for p in sys.argv[1:4]),producer_hash(Path(__file__).parent))
