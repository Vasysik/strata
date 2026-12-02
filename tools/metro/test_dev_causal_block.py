"""Actual source test of the demand/terrain block; no synthetic history."""
import sys
from pathlib import Path

from export_dev_causal_block import build_cluster, open_cluster
from export_dev_exteriors import build, canonical
from verify_seam_approaches import require

EXPECTED = "7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119"
PILOT_A = "782b10fef19a8601a08393c171fe37f8aa5ac54dbed57bbc6fc342efdf727ffb"
PILOT_B = "3441aa270ee54cd749a90004a8e4a0b6d5b54f811473e32895a646e18bacc0e8"
DIAGONAL=(
    "c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9",
    "2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb",
)


def test(raw, ar):
    block=build_cluster(raw,ar)
    require(block["content_sha256"]==EXPECTED and canonical(block)==canonical(build_cluster(raw,ar)),
            "changed or nondeterministic block")
    stats=block["stats"]
    require(len(block["indexed_lots"])==44 and block["built_count"]==37 and len(block["rejected"])==7,
            "changed support acceptance")
    require(stats["purpose"]=={"housing":33,"workshop":3,"public":1}
            and stats["levels"]=={1:4,3:16,5:17} and stats["rotated_lots"]==9,
            "not the same causal/massing variety")
    require(not block["a05_admitted"] and not block["physics_accepted"]
            and not block["deliberately_connected_overbuilds"],"unproven feature promotion")
    meta,load,_=open_cluster(raw,ar)
    require(meta["indexed_lots"]==block["indexed_lots"],"lazy cluster index disagrees")
    civic=next(b for b in block["buildings"] if b["decision"]["purpose"]=="public")
    require(load(civic["parcel_id"])==civic,"civic request not deterministic")
    t=civic["decision"]["source_terraces"]
    require(t[1]["sill_cm"]-t[0]["sill_cm"]==57 and
            not civic["decision"]["access"]["foot_access_accepted"],"civic clearances fabricated")
    try:
        load("0"*64)
    except ValueError as exc:
        require("not indexed" in str(exc),"wrong negative outcome")
    else:
        raise AssertionError("foreign parcel accepted")
    require(build(raw,ar,(-1,0),1,18000)["content_sha256"]==PILOT_A and
            build(raw,ar,(-1,0),1,18000,DIAGONAL)["content_sha256"]==PILOT_B,
            "old pilot receipts were modified")
    print("PASS 37 causal parcels, dry support, actual terraced public building, unchanged pilots")


if __name__=="__main__":
    test(Path(sys.argv[1]).read_bytes(),Path(sys.argv[2]).read_bytes())
