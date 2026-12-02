#!/usr/bin/env python3
"""Read-only QA of a STRATA HQ metro planning ZIP. Does not accept gameplay."""
import argparse
import collections
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import struct
import zipfile


def sha(b):
    return hashlib.sha256(b).hexdigest()


def streets(rows):
    angles = collections.Counter()
    points = collections.Counter()
    segments = []
    curves = 0
    for row in rows:
        path = [tuple(map(int, point.split(','))) for point in row[5].split(';')]
        if len(path) < 2 or any(len(p) != 2 for p in path):
            raise ValueError(f"{row[2]}: malformed street")
        points[len(path)] += 1
        vectors = []
        for a, b in zip(path, path[1:]):
            dx, dz = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dz)
            if not length:
                raise ValueError(f"{row[2]}: zero-length street segment")
            orientation = math.degrees(math.atan2(dz, dx)) % 180
            angles[f"{round(orientation, 1) % 180:g}"] += 1
            segments.append((orientation, length))
            vectors.append((dx, dz))
        if any(a[0]*b[1] != a[1]*b[0] for a, b in zip(vectors, vectors[1:])):
            curves += 1
    total_length = sum(length for _, length in segments)
    # For exact locking, any observed orientation is a valid grid reference.
    # This catches a rotated grid without comparing every pair of segments.
    fixed = bool(segments) and all(
        abs(math.remainder(angle - segments[0][0], 45)) < 1e-7
        for angle, _ in segments
    )
    # Independent descriptive metric: high on a rotated modular grid, low
    # for bearings distributed around all axes. It is not a pass threshold.
    def coherence(period):
        if not total_length:
            return None
        a = sum(math.cos(angle * math.tau / period) * length for angle, length in segments)
        b = sum(math.sin(angle * math.tau / period) * length for angle, length in segments)
        return round(math.hypot(a, b) / total_length, 6)
    return {
        "street_count": sum(points.values()),
        "vertices_per_street": dict(sorted(points.items())),
        "segment_bearing_count_deg": dict(sorted(angles.items(), key=lambda p: float(p[0]))),
        "non_collinear_street_count": curves,
        "global_exact_rotatable_45_lock": fixed,
        "length_weighted_mod45_coherence": coherence(45),
        "length_weighted_mod90_coherence": coherence(90),
    }


def nature(data):
    if data[:8] != b"STRNATD1":
        raise ValueError("invalid nature magic")
    level, _, side, x, z, step, stride, _ = struct.unpack_from("<BBHqqIHH", data, 40)
    if side < 2 or not step or stride != 32 or len(data) != 68 + side**2 * stride:
        raise ValueError("invalid STRNATD1 shape")
    heights = [struct.unpack_from("<i", data, 68 + j*stride)[0] for j in range(side**2)]
    def percentile(values, p):
        return sorted(values)[round((len(values) - 1) * p)]
    local = []
    for z in range(side - 1):
        for x in range(side - 1):
            i = z * side + x
            h = [heights[j] for j in (i, i+1, i+side, i+side+1)]
            local.append(max(h)-min(h))
    return {
        "level": level, "side": side, "step_cm": step,
        "total_sampled_relief_cm": max(heights)-min(heights),
        "one_sample_square_relief_cm_p10_p50_p90": [percentile(local, p) for p in (.1,.5,.9)],
        "establishes_runtime_street_relief": False,
    }


def audit(data, expected):
    digest = sha(data)
    if expected and digest != expected.lower():
        raise ValueError(f"ZIP digest mismatch: {digest}")
    reports, all_rows = {}, []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("ambiguous duplicate ZIP members")
        for file in sorted(n for n in names if PurePosixPath(n).name == "metro.tsv"):
            prefix = file[:-len("metro.tsv")]
            tracked = set()
            for row in archive.read(prefix+"SHA256SUMS").decode().splitlines():
                h, member = row.split(maxsplit=1)
                member = member.lstrip("*")
                if PurePosixPath(member).name != member or member in tracked:
                    raise ValueError(f"invalid or duplicate manifest member: {member}")
                if sha(archive.read(prefix+member)) != h:
                    raise ValueError(f"member digest mismatch: {prefix+member}")
                tracked.add(member)
            if not {"metro.tsv", "metrics.json", "nature.bin", "water.json"} <= tracked:
                raise ValueError(f"incomplete manifest: {prefix}")
            rows = [r.split("\t") for r in archive.read(file).decode().splitlines()]
            srows = [r for r in rows if r[0] == "S"]
            all_rows.extend(srows)
            metrics = json.loads(archive.read(prefix+"metrics.json"))
            facts = streets(srows)
            lots = sum(r[0] == "L" for r in rows)
            if lots != metrics["lots"] or facts["street_count"] != metrics["streets"]:
                raise ValueError(f"record count mismatch: {prefix}")
            reports[prefix.rstrip("/") or "."] = {
                **facts, "lots": lots, "buildings_generated_reported": metrics["buildings_generated"],
                "physical_transport_accepted_reported": metrics["physical_transport_accepted"],
                "proposed_roads_reported": metrics["proposed_roads"],
                "proposed_rail_reported": metrics["proposed_rail"],
                "checked_trunk_bends_reported": metrics["checked_curved_road_bends"],
                "nature": nature(archive.read(prefix+"nature.bin")),
            }
    if not reports:
        raise ValueError("no metro.tsv planning exports")
    return {"zip_sha256": digest, "regions": reports, "street_totals": streets(all_rows),
            "interpretation": "Planning only. Does not accept a playable city, visuals, or runtime geometry."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        def road(geometry): return ["S", "0", "control", "1", "500", geometry]
        grid = streets([road("0,0;7,1"),road("0,0;6,8"),road("0,0;-1,7")])
        assert grid["global_exact_rotatable_45_lock"] and grid["non_collinear_street_count"] == 0
        organic = streets([road("0,0;10,2;19,8"),road("4,10;18,11")])
        assert not organic["global_exact_rotatable_45_lock"] and organic["non_collinear_street_count"] == 1
        flat = struct.pack("<8s32xBBHqqIHH", b"STRNATD1",0,0,2,0,0,100,32,0) + b'\0'*128
        assert nature(flat)["one_sample_square_relief_cm_p10_p50_p90"] == [0,0,0]
        print("PASS rotated-grid negative, curving positive, flat nature negative controls")
    if args.archive:
        print(json.dumps(audit(args.archive.read_bytes(), args.sha256), indent=2))
    elif not args.self_test:
        parser.error("provide a planning ZIP or --self-test")


if __name__ == "__main__":
    main()
