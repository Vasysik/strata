"""Package verified Rust records. No generation; only lossless vertex projection."""
import base64
import csv
import hashlib
import io
import json
import struct
import sys
import zipfile
from pathlib import Path

WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
PARCEL = "4c05bcfe25fc2d96d9c7df8951ca3a93cdcf20c0ff5d036ebb276358325c54c7"
ZIP_HASH = "18c8ee70a47a4157d58a4aad0f99053408b01315e8b8328c5ddecfe82dc37c1f"
W, H = 801, 401
HERE = Path(__file__).resolve().parent


def sha(b):
    return hashlib.sha256(b).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def c1(kind, b):
    return sha(b"STRATA/record/C1\0" + struct.pack("<H", kind) + b)


def stage(archive, out):
    require(sha(archive.read_bytes()) == ZIP_HASH, "unexpected producer archive")
    out.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        def read(p):
            return z.read(p)

        def rows(p):
            return list(csv.DictReader(io.StringIO(read(p).decode())))

        receipt = json.loads(read("hashes.json"))
        require(len(receipt) == 240 and all(sha(read(p)) == v for p, v in receipt.items()), "producer receipt mismatch")
        manifest = read("genesis/manifest.bin")
        require(len(manifest) == 160 and sha(b"STRATA/world/C1\0" + manifest) == WORLD, "WorldId mismatch")
        handoff = json.loads(read("history/handoff.json"))
        require(handoff["world"] == WORLD and handoff["manifest"] == manifest.hex() and handoff["parcel"] == PARCEL, "handoff identity")
        selected = [p for p in handoff["grade_patches"] if p["parcel"] == PARCEL]
        require(len(selected) == 1, "selected grade patch")
        data = {"world": WORLD, "parcel": PARCEL, "producer": ZIP_HASH, "bounds": selected[0], "approach": handoff["approach"], "entrance": handoff["entrance"], "patches": handoff["grade_patches"], "grids": [], "hashes": [], "cells": []}
        source = {"hashes.json", "genesis/manifest.bin", "genesis/generator.txt", "genesis/params.txt", "genesis/world-id.txt", "genesis/SHA256SUMS", "history/handoff.json", "history/selected-parcel.bin", "history/records.json", "terrain/triangles.bin", "terrain/region-evidence.txt", "terrain/grade.csv", "terrain/approach-evidence.csv"}
        natural = {}
        for layer in (0, 1):
            grid = [None] * (W * H)
            hashes = [None] * 3200
            for name, start in (("west", -40), ("east", 0)):
                stem = f"terrain/{name}-{layer}"
                raw = read(stem + ".bin")
                index = rows(stem + ".csv")
                require(len(raw) == 1600 * 1057 and len(index) == 1600, "tile count")
                source.update((stem + ".bin", stem + ".csv"))
                if layer == 0:
                    require(raw == read("history/diagnostics/nature/" + name + "-0.bin"), "natural bytes changed")
                for i, row in enumerate(index):
                    cx, cz = start + i % 40, i // 40
                    b = raw[i * 1057:(i + 1) * 1057]
                    require(b[:2] == b"\x01\0" and b[2:34].hex() == WORLD, "tile identity")
                    require(struct.unpack_from("<qqIBqqqII", b, 34) == (cx, cz, 6, layer, cx*10000, 0, cz*10000, 1000, 121), "tile header")
                    require((int(row["cx"]), int(row["cz"])) == (cx, cz) and c1(10, b) == row["hash"], "tile hash")
                    hashes[cz * 80 + cx + 40] = row["hash"]
                    if (cx, cz) in {(2,17),(3,17),(4,17),(5,17)}:
                        require(b == read(f"history/tile-{cx}-{cz}-{layer}.bin"), "A04 tile mismatch")
                    for j, y in enumerate(struct.unpack_from("<121q", b, 87)):
                        k = (cz * 10 + j // 11) * W + (cx + 40) * 10 + j % 11
                        require(grid[k] is None or grid[k] == y, "vertex seam mismatch")
                        grid[k] = y
            require(None not in grid and None not in hashes, "incomplete grid")
            data["grids"].append(base64.b64encode(struct.pack(f"<{len(grid)}i", *grid)).decode())
            data["hashes"].append(hashes)
            if layer == 0:
                natural = grid
            else:
                data["range"] = [min(min(natural), min(grid)), max(max(natural), max(grid))]
                deltas = [b-a for a,b in zip(natural,grid)]
                data["delta"] = [min(deltas), max(deltas), sum(v != 0 for v in deltas)]
        root = "history/diagnostics/nature/"
        cell_rows = rows(root + "cells.csv")
        cells = {(int(c["x"]),int(c["z"])): {k:int(v) if v else None for k,v in c.items()} for c in cell_rows}
        require(len(cell_rows) == len(cells) == 512 and set(cells) == {(x,z) for z in range(16) for x in range(-16,16)}, "query coverage")
        raw = read(root + "queries.bin")
        offset = 0
        seen = set()
        for row in rows(root + "queries.csv"):
            key = int(row["x"]), int(row["z"])
            n = int(row["length"])
            b = raw[offset:offset+n]
            require(key not in seen and int(row["offset"]) == offset and len(b) == n and b[:2] == b"\x01\0" and b[2:34].hex() == WORLD and c1(1,b) == row["hash"], "query hash")
            seen.add(key)
            c = cells[key]
            require(struct.unpack_from("<qqIBqq", b,34) == (key[0]*25000,key[1]*25000,0,0,c["natural_y"],c["natural_y"]), "query projection")
            present = b[71]
            require(present in (0,1), "water tag")
            water = struct.unpack_from("<q",b,72)[0] if present else None
            fields = tuple(c[k] for k in ("slope_permille","biome","soil","resource","moisture","flood_risk","suitability"))
            require(water == c["water_y"] and struct.unpack_from("<I6H",b,72+8*present) == fields and b[-1] == c["quality"], "query attributes")
            c["hash"] = row["hash"]
            offset += n
        require(offset == len(raw) and len(seen) == 512, "query completeness")
        data["cells"] = [cells[x,z] for z in range(16) for x in range(-16,16)]
        data["diagnostics"] = json.loads(read(root + "diagnostics.json"))
        require(data["diagnostics"]["world"] == WORLD and len(data["approach"]) == 239, "diagnostic identity")
        source.update(root + f for f in ("cells.csv","queries.csv","queries.bin","diagnostics.json","seam.csv"))
        source.update(f"history/tile-{cx}-17-{layer}.bin" for cx in range(2,6) for layer in (0,1))
        for p in sorted(source):
            f = out / "source" / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(read(p))
        data["summary"] = {"tiles":6400,"vertices_per_layer":W*H,"queries":512,"source_files":len(source),"verified_receipt":len(receipt),"water_samples":sum(c["water_y"] is not None for c in data["cells"])}
        template = (HERE / "viewer.html").read_text()
        require(template.count("__DATA__") == 1, "template marker")
        (out / "index.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":")).replace("<","\\u003c")),encoding="utf-8")
        (out / "preview-receipt.json").write_text(json.dumps({k:data[k] for k in ("world","parcel","producer","summary","range","delta")},indent=2)+"\n")
        receipt_out = {str(f.relative_to(out)):sha(f.read_bytes()) for f in sorted(out.rglob("*")) if f.is_file()}
        (out / "SHA256SUMS.json").write_text(json.dumps(receipt_out,indent=2)+"\n")
        print((out / "preview-receipt.json").read_text())


if __name__ == "__main__":
    stage(Path(sys.argv[1]),Path(sys.argv[2]))
