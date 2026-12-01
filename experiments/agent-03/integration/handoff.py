"""Convert actual A04 handoff JSON, then verify its tiles against A03 records."""
import csv
import hashlib
import json
import struct
import sys
from pathlib import Path


def main():
    mode, manifest_path, handoff_path, target_path = sys.argv[1:]
    manifest = Path(manifest_path).read_bytes()
    if len(manifest) != 160:
        raise ValueError("manifest length")
    world = hashlib.sha256(b"STRATA/world/C1\0" + manifest).hexdigest()
    handoff = json.loads(Path(handoff_path).read_text())
    if handoff["world"] != world or handoff["manifest"] != manifest.hex():
        raise ValueError("A04 WorldId/manifest mismatch")
    patches = handoff["grade_patches"]
    if not 0 < len(patches) <= 4096:
        raise ValueError("missing/oversized A04 overlay")
    keys = ("parcel", "min_x", "min_z", "max_x", "max_z", "epoch", "delta_cm")
    if mode == "prepare":
        with Path(target_path).open("w", newline="") as out:
            out.write(world + "\n")
            writer = csv.writer(out, lineterminator="\n")
            for patch in patches:
                writer.writerow([patch[key] for key in keys])
        return
    if mode != "verify":
        raise ValueError("unknown mode")
    root = Path(target_path)
    index = {}
    for layer in (0, 1):
        for name in ("west", "east"):
            blob = (root / f"{name}-{layer}.bin").read_bytes()
            assert len(blob) == 1600 * 1057
            with (root / f"{name}-{layer}.csv").open() as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == 1600
            for i, row in enumerate(rows):
                record = blob[i * 1057:(i + 1) * 1057]
                assert record[:2] == b"\x01\0" and record[2:34].hex() == world
                cx, cz = struct.unpack_from("<qq", record, 34)
                assert (cx, cz) == (int(row["cx"]), int(row["cz"]))
                assert record[54] == layer
                assert hashlib.sha256(b"STRATA/record/C1\0\x0a\0" + record).hexdigest() == row["hash"]
                assert struct.unpack_from("<I", record, 83)[0] == 121
                index[(layer, cx, cz)] = list(struct.unpack_from("<121q", record, 87))
    checked = 0
    for tile in handoff["engineered_tiles"]:
        cx, cz = tile["chunk"]
        assert tile["step_cm"] == 1000
        assert index[(0, cx, cz)] == tile["natural"]
        assert index[(1, cx, cz)] == tile["surface"]
        checked += 1
    assert checked > 0
    print(f"A04 handoff: {checked} tiles equal A03 exact records; world={world}")


if __name__ == "__main__":
    main()
