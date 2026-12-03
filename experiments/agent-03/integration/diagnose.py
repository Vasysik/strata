"""Read actual A03 type-1 evidence. Mirrors A04 *diagnostic predicates only*."""
import csv
import hashlib
import json
import struct
import sys
from collections import Counter, deque
from pathlib import Path


def main(root):
    root = Path(root)
    manifest = (root / "manifest.bin").read_bytes()
    if len(manifest) != 160:
        raise ValueError("manifest length")
    world = hashlib.sha256(b"STRATA/world/C1\0" + manifest).hexdigest()
    if (root / "world.txt").read_text().splitlines()[0] != world:
        raise ValueError("WorldId mismatch")
    with (root / "cells.csv").open(newline="") as stream:
        raw = list(csv.DictReader(stream))
    cells = {
        (int(row["x"]), int(row["z"])): {
            k: int(v) if v else None for k, v in row.items()
        }
        for row in raw
    }
    if len(raw) != 512 or set(cells) != {
        (x, z) for x in range(-16, 16) for z in range(16)
    }:
        raise ValueError("wrong fixed-pair cells")
    # Verify the records and their CSV projection, not merely two equal strings.
    blob = (root / "queries.bin").read_bytes()
    with (root / "queries.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    offset = 0
    if len(rows) != 512:
        raise ValueError("wrong query index length")
    seen = set()
    for row in rows:
        key = (int(row["x"]), int(row["z"]))
        if key in seen or int(row["offset"]) != offset:
            raise ValueError("duplicate or noncontiguous query")
        seen.add(key)
        n = int(row["length"])
        data = blob[offset:offset + n]
        if len(data) != n or data[:2] != b"\x01\0" or data[2:34].hex() != world:
            raise ValueError("bad query bytes")
        if hashlib.sha256(b"STRATA/record/C1\0\x01\0" + data).hexdigest() != row["hash"]:
            raise ValueError("query hash mismatch")
        x, z, epoch, layer, natural, surface = struct.unpack_from("<qqIBqq", data, 34)
        c = cells[key]
        if (x, z, epoch, layer, natural, surface) != (
            key[0] * 25_000, key[1] * 25_000, 0, 0, c["natural_y"], c["natural_y"]
        ):
            raise ValueError("query coordinate/height projection mismatch")
        p = 71
        present = data[p]
        p += 1
        if present not in (0, 1):
            raise ValueError("invalid water tag")
        water = struct.unpack_from("<q", data, p)[0] if present else None
        p += 8 * present
        fields = struct.unpack_from("<I6H", data, p)
        expected = tuple(c[k] for k in (
            "slope_permille", "biome", "soil", "resource", "moisture", "flood_risk", "suitability"
        ))
        if water != c["water_y"] or fields != expected or data[-1] != c["quality"]:
            raise ValueError("query projection mismatch")
        offset += n
    if offset != len(blob):
        raise ValueError("trailing query data")

    def land(p):
        c = cells[p]
        return c["water_y"] is None and c["biome"] == 1 and c["flood_risk"] < 800 and c["slope_permille"] <= 160

    def reason(p):
        c = cells[p]
        if c["water_y"] is not None or c["biome"] != 1:
            return "water"
        if c["flood_risk"] >= 800:
            return "flood"
        if c["slope_permille"] > 160:
            return "slope"
        if c["suitability"] <= 100:
            return "suitability"
        if p[0] == 0 or p[1] == 0:
            return "boundary"
        return "eligible"

    def neighbors(p):
        x, z = p
        return [(x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1)]

    eligible = {p for p in cells if reason(p) == "eligible"}
    summary = {"world": world, "quality": 0, "regions": {}, "reachability": {}}
    for rx in (-1, 0):
        points = [p for p in cells if p[0] // 16 == rx]
        summary["regions"][str(rx)] = {
            "height_cm": [min(cells[p]["natural_y"] for p in points), max(cells[p]["natural_y"] for p in points)],
            "slope_permille": [min(cells[p]["slope_permille"] for p in points), max(cells[p]["slope_permille"] for p in points)],
            "first_rejection": dict(Counter(reason(p) for p in points)),
            "eligible_count": sum(p in eligible for p in points),
        }
    for label, limit in (("road", 3500), ("rail", 1500)):
        dry = {p for p in cells if land(p)}
        unseen = set(dry)
        cross = 0
        components = []
        seam_edges = []
        for z in range(16):
            p, q = (-1, z), (0, z)
            if p in dry and q in dry and abs(cells[p]["natural_y"] - cells[q]["natural_y"]) <= limit:
                seam_edges.append(z)
        while unseen:
            first = min(unseen)
            queue = deque([first])
            unseen.remove(first)
            part = {first}
            while queue:
                p = queue.popleft()
                for q in neighbors(p):
                    if q in unseen and abs(cells[p]["natural_y"] - cells[q]["natural_y"]) <= limit:
                        unseen.remove(q)
                        part.add(q)
                        queue.append(q)
            west = sum(p in eligible and p[0] < 0 for p in part)
            east = sum(p in eligible and p[0] > 0 for p in part)
            cross += west * east
            components.append({"cells": len(part), "eligible_west": west, "eligible_east": east})
        summary["reachability"][label] = {
            "rise_limit_cm": limit, "seam_edges_z": seam_edges,
            "cross_region_eligible_pairs": cross, "components": components,
        }
    # This is graph connectivity, not the history/parcel/entrance acceptance gate.
    summary["scope"] = "Natural graph only; A04 actual route, history and parcel predicates remain authoritative"
    (root / "diagnostics.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
