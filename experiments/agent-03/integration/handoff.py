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

    # Actual route clearance is tested against exactly the triangles used by
    # renderer/controller, not against the independent rectangular query.
    def mesh_height(x, z):
        cx, lx = divmod(x, 10_000)
        cz, lz = divmod(z, 10_000)
        ix, tx = divmod(lx, 1000)
        iz, tz = divmod(lz, 1000)
        h = index[(1, cx, cz)]
        a = iz * 11 + ix
        b, c, d = a + 1, a + 11, a + 12
        if tx + tz <= 1000:
            return (h[a] * (1000 - tx - tz) + h[b] * tx + h[c] * tz) // 1000
        return (h[b] * (1000 - tz) + h[c] * (1000 - tx) + h[d] * (tx + tz - 1000)) // 1000

    route = handoff["approach"]
    if not route:
        raise ValueError("missing A04 approach")
    max_error = 0
    previous = None
    with (root / "approach-evidence.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["x_cm", "z_cm", "declared_y_cm", "mesh_y_cm", "error_cm"])
        for x, y, z in route:
            actual = mesh_height(x, z)
            error = abs(actual - y)
            max_error = max(max_error, error)
            writer.writerow([x, z, y, actual, error])
            if previous is not None:
                px, py, pz = previous
                run = abs(x - px) + abs(z - pz)
                if run and abs(actual - py) * 1000 > run * 120:
                    raise ValueError("A04 approach exceeds 120 permille on exact terrain triangles")
            previous = (x, actual, z)
    if max_error > 5:
        raise ValueError(f"A04 approach differs from actual mesh by {max_error} cm")
    ex, ey, ez = handoff["entrance"]
    if abs(mesh_height(ex, ez) - ey) > 5:
        raise ValueError("A04 entrance differs from exact mesh by >5 cm")
    print(f"A04 handoff: {checked} tiles equal A03 exact records; world={world}; approach max error={max_error} cm")


if __name__ == "__main__":
    main()
