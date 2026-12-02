"""Actual A03 -> C1 carrier regression; needs exact #47 artifact 15641783493."""
import base64
import hashlib
import io
import struct
import sys
import zipfile
from pathlib import Path

from export_dev_terrain_c1 import build, canonical, producer_hash
from verify_seam_approaches import require
from verify_seam_profile import Tile

RECT = (-11, 4, -8, 5)
BODY_HASH = "b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896"
SOURCE_ID = "c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f"


def patched_height(raw, region, ix, iz, change):
    prefix=f"{region[0]}_{region[1]}/"
    out=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(out,"w") as w:
        tile, tab = z.read(prefix+"nature.bin"),z.read(prefix+"metro.tsv")
        tile_new=bytearray(tile)
        offset=68+(iz*41+ix)*32
        struct.pack_into("<i",tile_new,offset,struct.unpack_from("<i",tile,offset)[0]+change)
        hs=lambda x: hashlib.sha256(x).hexdigest().encode()
        tab_new=tab.replace(hs(tile),hs(tile_new),1)
        require(tab_new!=tab,"terrain header did not change")
        for n in z.namelist():
            b=z.read(n)
            if n==prefix+"nature.bin":b=tile_new
            if n==prefix+"metro.tsv":b=tab_new
            if n==prefix+"SHA256SUMS":
                b=b.replace(hs(tile),hs(tile_new),1).replace(hs(tab),hs(tab_new),1)
            w.writestr(n,b)
    return out.getvalue()


def reject(raw,rect,code,why):
    try:
        build(raw,rect,code)
    except ValueError as exc:
        require(why in str(exc),f"unexpected rejection {exc}")
        print(f"PASS rejected {why}")
        return
    raise AssertionError(f"expected rejection {why}")


def test(raw,code):
    require(hashlib.sha256(raw).hexdigest()==
            "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17","wrong source")
    r=build(raw,RECT,code)
    require(r["content_sha256"]==BODY_HASH and r["experimental_source_world_id"]==SOURCE_ID,
            "changed verified bytes or mixed world")
    require(canonical(r)==canonical(build(raw,RECT,code)), "non-deterministic terrain package")
    require(len(r["chunks"])==8 and r["max_quantization_cm"]=={"numerator":8000,"denominator":10000},
            "unexpected tile count or precision")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        tile=Tile(archive.read("-1_0/nature.bin"),archive.read("-1_0/metro.tsv").decode().splitlines()[0].split("\t"))
    for item in r["chunks"]:
        raw_record=base64.b64decode(item["record_b64"],validate=True)
        require(len(raw_record)==1057 and hashlib.sha256(raw_record).hexdigest()==item["raw_sha256"],
                "invalid type 10 record")
        cx,cz=item["chunk"]
        for i,y_record in enumerate(struct.unpack_from("<121q",raw_record,87)):
            x,z=cx*10000+(i%11)*1000,cz*10000+(i//11)*1000
            y_a03,wet=tile.ground(x,z)
            require(y_record==y_a03 and not wet,"A03 independent fixture check failed")
    print("PASS 8 complete dry C1-wire records / 968 A03 height comparisons")
    reject(raw,(-11,4,-8,6),code,"water or unresolved half-open source")
    reject(raw,(-12,3,-7,7),code,"water or unresolved")
    reject(raw,(-41,1,-39,3),code,"absent requested source region")
    reject(raw,(-100,-100,100,100),code,"complete bounded rectangle")
    reject(patched_height(raw,(0,0),0,0,1),(-1,7,0,9),code,"split or incompatible A03 source edge")
    reject(patched_height(raw,(-1,0),29,4,10000),RECT,code,"coarse slope exceeds explicit dry-pass limit")


if __name__=="__main__":
    test(Path(sys.argv[1]).read_bytes(),producer_hash(Path(__file__).parent))
