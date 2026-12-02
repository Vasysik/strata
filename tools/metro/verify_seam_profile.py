"""Build a source-bound sampled profile for one paired #47 road proposal.

This is an isolated engineering input, not a road mesh or collision admission.
Usage: python tools/metro/verify_seam_profile.py EXPORT.zip LEFT_X LEFT_Z RIGHT_X RIGHT_Z
"""
import argparse
import hashlib
import io
import json
import math
import struct
import zipfile
from pathlib import Path

from verify_seam_approaches import audit, require

REGION = 400000
TILE_STEP = 10000
SIDE = 41
HALF_WIDTH = 250  # proposed diagnostic width only, not a canonical road spec
SAMPLE_STEP = 100
GRADE = 120
WET_LIMIT = 800


def coords(point):
    return tuple(map(int, point.split(",")))


class Tile:
    def __init__(self, raw, head):
        self.raw = raw
        require(len(raw) == 68 + SIDE * SIDE * 32, "invalid nature tile length")
        require(raw[:8] == b"STRNATD1" and raw[40:42] == bytes(2), "missing near terrain")
        require(struct.unpack_from("<H", raw, 42)[0] == SIDE, "invalid tile dimensions")
        require(struct.unpack_from("<IHH", raw, 60) == (TILE_STEP, 32, 0), "invalid tile format")
        self.origin = struct.unpack_from("<qq", raw, 44)
        self.sha = hashlib.sha256(raw).hexdigest()
        require(self.sha == head[8] and raw[8:40].hex() == head[1], "terrain source commitment mismatch")
        require(self.origin == (int(head[3]) * REGION, int(head[4]) * REGION), "wrong tile origin")

    def cell(self, x, z):
        offset = 68 + (z * SIDE + x) * 32
        height, water = struct.unpack_from("<ii", self.raw, offset)
        flood = struct.unpack_from("<H", self.raw, offset + 16)[0]
        kind, flags = self.raw[offset + 30:offset + 32]
        require(abs(height) <= 1000000 and kind in (0, 1, 2, 3, 4)
                and not (flags & 16) and flood <= 1000, "missing or invalid detailed terrain/wetness")
        if kind in (1, 4):
            require(height <= water <= 1000000 and abs(water) <= 1000000, "missing or invalid water level")
        return height, water, flood, kind, flags

    def ground(self, x, z):
        gx, u = divmod(x - self.origin[0], TILE_STEP)
        gz, v = divmod(z - self.origin[1], TILE_STEP)
        require(0 <= gx < SIDE - 1 and 0 <= gz < SIDE - 1, "terrain sample outside tile")
        if u + v <= TILE_STEP:
            corners = ((gx, gz), (gx + 1, gz), (gx, gz + 1))
            weights = (TILE_STEP - u - v, u, v)
        else:
            corners = ((gx + 1, gz), (gx, gz + 1), (gx + 1, gz + 1))
            weights = (TILE_STEP - v, TILE_STEP - u, u + v - TILE_STEP)
        cells = [self.cell(*p) for p in corners]
        water_levels = {(water, kind) for h, water, _, kind, _ in cells if kind in (1, 4) and h < water}
        require(len(water_levels) <= 1, "conflicting water bodies")
        water_level = next(iter(water_levels), None)
        if water_level:
            water, kind = water_level
            require(all(h >= water or (cy, ck) == water_level for h, cy, _, ck, _ in cells), "water triangle conflict")
        height = sum(c[0] * w for c, w in zip(cells, weights))
        wet = (water_level is not None and height < water_level[0] * TILE_STEP
               or any(c[3] in (2, 3) or c[4] & 2 or c[2] >= WET_LIMIT for c in cells))
        return height // TILE_STEP, wet


def sample_profile(data, left, right):
    receipt = audit(data)
    match = next((s for s in receipt["seams"] if s["regions"] == [left, right]), None)
    require(match is not None, "adjacent region pair missing from export")
    require(match["status"] == "paired_proposals_only", "seam does not have two approaches")
    require(match["candidate_has_lots_at_both_anchors"], "missing street-bound lots at approach")
    tiles = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            if name.endswith("/metro.tsv"):
                head = archive.read(name).decode().splitlines()[0].split("\t")
                k = (int(head[3]), int(head[4]))
                if k in (left, right):
                    tiles[k] = Tile(archive.read(name.removesuffix("metro.tsv") + "nature.bin"), head)
    require(set(tiles) == {left, right}, "required detailed terrain missing")
    axis = 0 if left[0] != right[0] else 1
    gate = coords(match["gate_cm"])
    # The exact overlapping natural grid edge must agree before sampling.
    for i in range(SIDE):
        a = (40, i) if axis == 0 else (i, 40)
        b = (0, i) if axis == 0 else (i, 0)
        require(tiles[left].cell(*a) == tiles[right].cell(*b), "detailed terrain seam mismatch")
    path = list(map(coords, match["path_cm"]))
    profile = []
    min_height, max_height = 1000001, -1000001
    max_grade = wet_samples = wet_centers = samples = 0
    gate_sections = 0
    for segment, (a, b) in enumerate(zip(path, path[1:])):
        dx, dz = b[0] - a[0], b[1] - a[1]
        length = math.isqrt(dx * dx + dz * dz)
        require(length >= SAMPLE_STEP, "sub-sample or zero-length segment")
        sample_length = length + (length * length != dx * dx + dz * dz)
        n = (sample_length + SAMPLE_STEP - 1) // SAMPLE_STEP
        # Audit both tangents at each turn, avoiding an unchecked seam cross-section.
        previous = None
        for i in range(n + 1):
            x, z = a[0] + dx * i // n, a[1] + dz * i // n
            center = None
            if (x, z) == gate:
                gate_sections += 1
            for offset in (-HALF_WIDTH, -(HALF_WIDTH // 2), 0, HALF_WIDTH // 2, HALF_WIDTH):
                u, v = x - dz * offset // length, z + dx * offset // length
                key = (u // REGION, v // REGION)
                require(key in tiles, "missing detailed terrain inside cross-section")
                y, wet = tiles[key].ground(u, v)
                min_height, max_height = min(min_height, y), max(max_height, y)
                wet_samples += wet
                samples += 1
                if offset == 0:
                    center = y
                    wet_centers += wet
            if previous is not None:
                sx, sz, sy = previous
                run = math.isqrt((x - sx) ** 2 + (z - sz) ** 2)
                rise = abs(center - sy)
                require(run > 0, "duplicate centerline station")
                max_grade = max(max_grade, (rise * 1000 + run - 1) // run)
            previous = (x, z, center)
            if i == 0:
                profile.append(previous)
        profile.append(previous)
    profile = list(dict.fromkeys(profile))
    require(gate_sections == 2, "gate does not join exactly two centerline segments")
    status = "blocked_wet" if wet_samples else ("blocked_grade" if max_grade > GRADE else "sampled_profile_only")
    return {
        "status": status, "physical_transport_accepted": False, "buildings_accepted": False,
        "archive_sha256": receipt["archive_sha256"], "planning_context": receipt["planning_context"],
        "tile_sha256": {str(k): t.sha for k, t in sorted(tiles.items())},
        "regions": [left, right], "gate_cm": gate, "half_width_cm": HALF_WIDTH,
        "station_spacing_limit_cm": SAMPLE_STEP, "grade_limit_permille": GRADE,
        "max_sampled_center_grade_permille": max_grade, "wet_samples": wet_samples,
        "wet_centers": wet_centers, "cross_section_samples": samples,
        "height_range_cm": [min_height, max_height], "centerline_waypoints_xzy_cm": profile,
        "ends": match["ends"],
        "limitations": "sampled proposal; no engineered fill/cut, swept continuous footprint, cross slope, curve, junction, mesh, or collider admission",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive")
    p.add_argument("regions", nargs=4, type=int)
    args = p.parse_args()
    a, b = tuple(args.regions[:2]), tuple(args.regions[2:])
    print(json.dumps(sample_profile(Path(args.archive).read_bytes(), a, b), sort_keys=True, indent=2))
