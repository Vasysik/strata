"""Regression of the A00 engineering/intake checks on actual #47 artifact 15641783493."""
import hashlib
import io
import sys
import zipfile
from collections import Counter
from pathlib import Path

from export_neighborhood_intake import intake
from verify_seam_profile import sample_profile
from verify_seam_approaches import require


def replace_tile(raw, remove):
    name = "-1_0/nature.bin"
    out_bytes = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src, zipfile.ZipFile(out_bytes, "w") as out:
        original = src.read(name)
        altered = original[:68] + bytes([original[68] ^ 1]) + original[69:]
        for n in src.namelist():
            b = src.read(n)
            if n == name:
                if remove:
                    continue
                b = altered
            if n == "-1_0/SHA256SUMS":
                b = b.replace(hashlib.sha256(original).hexdigest().encode(),
                              hashlib.sha256(altered).hexdigest().encode())
            out.writestr(n, b)
    return out_bytes.getvalue()


def rejects(call, exc, fragment):
    try:
        call()
    except exc as error:
        require(fragment in str(error), f"unexpected rejection reason: {error}")
        print(f"PASS rejected: {fragment}")
        return
    raise AssertionError(f"expected rejection: {fragment}")


def test(raw):
    require(hashlib.sha256(raw).hexdigest() ==
            "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17",
            "this regression requires exact producer artifact 15641783493")
    result = sample_profile(raw, (-1, 0), (0, 0))
    require(result["status"] == "blocked_wet" and not result["physical_transport_accepted"],
            "a restricted cross-section must not become admitted geometry")
    require((result["cross_section_samples"], result["wet_samples"], result["wet_centers"],
             result["max_sampled_center_grade_permille"]) == (13085, 832, 0, 110),
            "unexpected sample counts")
    print("PASS actual route is blocked by its side samples, not its centerline")
    rejects(lambda: sample_profile(raw, (0, 0), (1, 0)), ValueError,
            "seam does not have two approaches")
    rejects(lambda: sample_profile(replace_tile(raw, False), (-1, 0), (0, 0)),
            ValueError, "terrain source commitment mismatch")
    rejects(lambda: sample_profile(replace_tile(raw, True), (-1, 0), (0, 0)),
            KeyError, "-1_0/nature.bin")
    area = intake(raw, (-1, 0), 1, 18000)
    require(not area["buildings_accepted"] and not area["physics_accepted"],
            "organic lots alone are not buildings")
    counts = Counter(site["organic_purpose"] for site in area["sites"])
    require(counts == {"housing": 63, "workshop": 6, "public": 5}, "unexpected purpose counts")
    require(not area["rejected_source_lots"], "unexpected invalid historic street attachments")
    print("PASS real oriented neighborhood intake has 74 eligible proposal sites, zero admitted buildings")


if __name__ == "__main__":
    test(Path(sys.argv[1]).read_bytes())
