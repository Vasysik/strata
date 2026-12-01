"""Compare exact same-source A05 native and A07 Chromium WASM primary routes.

Usage: python web/compare-route.py NATIVE_DIR BROWSER_DIR GPU_CATALOG
NATIVE_DIR: A05 a07-trace.csv, route-status.txt, renderer-sources-native.json.
BROWSER_DIR: a07-s1-route.csv, a07-s1-result.json from s1-browser-route.py.
GPU_CATALOG: actual uploaded A02/A10 source catalog, not CPU-only catalog.
"""
import csv
import json
import math
import sys
from pathlib import Path

native, browser, catalog = map(Path, sys.argv[1:4])
primary = ["street", "entry", "stairs", "apartment", "return"]
native_hashes = json.loads((native / "renderer-sources-native.json").read_text())
gpu_hashes = json.loads(catalog.read_text())
for key in ("worldId", "planHash", "tileHashes"):
    if native_hashes[key] != gpu_hashes[key]:
        raise SystemExit("different source " + key)
summary = json.loads((browser / "a07-s1-result.json").read_text())
if (not summary["ok"] or summary.get("runtime") != "chromium-wasm"
        or summary["worldId"] != gpu_hashes["worldId"]
        or summary["sourceHash"] != gpu_hashes["planHash"]
        or sorted(summary["tileHashes"]) != sorted(gpu_hashes["tileHashes"].values())):
    raise SystemExit("browser result missing/failed or source mismatch")
status = (native / "route-status.txt").read_text().splitlines()
if any(not any(line.startswith(phase + ": PASS ") for line in status) for phase in primary):
    raise SystemExit("native primary route not passed")

def read(path, browser_trace):
    rows = {}
    seen = []
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            phase = row["phase"]
            if phase not in primary:
                continue
            if not seen or seen[-1] != phase:
                seen.append(phase)
            tick = int(row["tick"])
            p = tuple(float(row[k]) for k in ("x_m", "y_m", "z_m"))
            if not all(math.isfinite(v) for v in p):
                raise SystemExit("nonfinite trace")
            if tick in rows and rows[tick] != p:
                raise SystemExit("conflicting duplicate tick")
            rows[tick] = p
            if browser_trace:
                eye = tuple(float(row[k]) for k in ("eye_x", "eye_y", "eye_z"))
                if int(row["recoveries"]) or math.dist(eye, (p[0], p[1]+1.63, p[2])) > 1e-8:
                    raise SystemExit("browser recovery or camera mismatch")
    if seen != primary or not rows or sorted(rows) != list(range(max(rows)+1)):
        raise SystemExit("missing route phase or noncontiguous tick trace")
    return rows

a = read(native / "a07-trace.csv", False)
b = read(browser / "a07-s1-route.csv", True)
if a.keys() != b.keys():
    raise SystemExit("native/browser tick count differs")
max_delta = max(math.dist(a[t], b[t]) for t in a)
if max_delta > 0.0001:
    raise SystemExit(f"native/browser divergence {max_delta:.9f} m")
print(json.dumps({"worldId": gpu_hashes["worldId"], "planHash": gpu_hashes["planHash"],
                  "tileHashes": gpu_hashes["tileHashes"], "ticks": max(a),
                  "max_delta_m": max_delta, "route": primary, "passed": True}, indent=2))
