"""Actual local alignment and blocked seam regression, #47 artifact 15641783493."""
import hashlib
import io
import json
import sys
import zipfile
from fractions import Fraction
from pathlib import Path

from export_dev_local_alignment import Source, build_local, build_seam
from verify_seam_approaches import require
from verify_seam_profile import Tile

BODY = "6379521e93e47de722177893dcdb5b091ebedbbe6eb726c7aca51bdd4ffb3e1e"
PATH = [(-101250,48750),(-97250,49750),(-94750,49250),(-88750,43750)]


def rejects(fn, why):
    try:
        fn()
    except ValueError as exc:
        require(why in str(exc),f"unexpected rejection {exc}")
        print(f"PASS rejected {why}")
        return
    raise AssertionError(f"expected rejection {why}")


def test(raw):
    require(hashlib.sha256(raw).hexdigest()==
            "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17","wrong source")
    result=build_local(raw)
    exact=json.dumps(result,sort_keys=True,separators=(",",":")).encode()
    require(hashlib.sha256(exact).hexdigest()==BODY and result==build_local(raw),
            "non-deterministic route or changed proof")
    require(result["centerline_xz_cm"]==PATH and result["non_axis_non_45_degree_segments"]==3
            and not result["physical_transport_accepted"],"incorrect route or unproven runtime promotion")
    require(result["straight_chord_blocker"]=="existing lot footprint","straight chord skipped lot clearance")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        tile=Tile(archive.read("-1_0/nature.bin"),archive.read("-1_0/metro.tsv").decode().splitlines()[0].split("\t"))
    count=0
    for segment in result["segments"]:
        require(Fraction(segment["conservative_directed_grade_permille"])<=120,"grade proof failed")
        for patch in segment["source_surface_patches_xyz_cm"]:
            for point in patch:
                x,y,z=map(Fraction,point)
                floor,wet=tile.ground(x,z)
                require(floor==y//1 and not wet,"patch is not on exact dry source")
                count+=1
    print(f"PASS actual continuous corridor with {count} rational source vertices")
    rejects(lambda:Source(raw,(0,0),(1,0)),"source has no paired proposal")
    probe=build_seam(raw)
    require(probe["status"]=="blocked_no_proven_route" and probe["blocked_side"]=="west"
            and not probe["physical_transport_accepted"] and "segments" not in probe,
            "known blocked inter-region seam was promoted")
    print("PASS original inter-region connector remains unadmitted")


if __name__=="__main__":
    test(Path(sys.argv[1]).read_bytes())
