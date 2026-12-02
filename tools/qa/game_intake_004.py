"""Independent A11 intake of the immutable A10 game, not a game packager."""
import argparse
import hashlib
import json
import math
import stat
import unittest
import zipfile
from pathlib import Path, PurePosixPath
from s1_receipt_004 import WORLD, decode, require, sha
from game_gpu_004 import native_expected, verify_gpu

PLAN = "5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1"
BUILD = "e999197905f8b03193042ae8600257567bc104c4"
RERUN = "d71479eac0e53c0f0d732625374e0fdc8aa5313f"
SPECS = {
    15554383794: (46775751596, BUILD, "cc0f7f91b69677a2ecb9300a12b17f18916b4333ce550b4793c49c282dc97dd7"),
    15553319700: (46777139207, RERUN, "292199bfdb9b15e897b329065529da9963eafbd99c6f84ea00a4e92d8dfd87fc"),
    15555024424: (46777139207, RERUN, "eca7bc775df54a82141874c9c65f675beb0df5cfe6710822039cb582fe4da939"),
}
WASM = "06cd95de5264498c5f9e1c120ab83ad1bf3b056adc0de470ea5670539ab421fb"
MANIFEST = "78d623e423a654c8272bac3db6e1d980c5a1c2331815655185954d516a10f08d"
MAX_FILE = 64 * 1024 * 1024
MAX_SITE = 128 * 1024 * 1024


def open_verified(root, aid):
    run, head, digest = SPECS[aid]
    meta = decode((root / f"{aid}.json").read_bytes())
    require(meta["id"] == aid and not meta["expired"]
            and meta["digest"] == "sha256:" + digest
            and meta["workflow_run"]["id"] == run
            and meta["workflow_run"]["head_sha"] == head, "artifact identity")
    path = root / f"{aid}.zip"
    require(path.stat().st_size <= 256 * 1024 * 1024, "archive size")
    with path.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == digest, "archive digest")
    return zipfile.ZipFile(path)


def safe_name(name):
    p = PurePosixPath(name)
    return bool(name and not p.is_absolute() and p.as_posix() == name
                and all(part not in ("", ".", "..") for part in p.parts)
                and "\\" not in name and ":" not in name and all(ord(c) >= 32 for c in name))


def site_entries(z):
    result = {}
    seen = set()
    total = 0
    require(len(z.infolist()) <= 20000, "ZIP entry limit")
    for item in z.infolist():
        name = item.orig_filename
        if not name.startswith("site/") or name == "site/":
            continue
        rel = name.removeprefix("site/").rstrip("/")
        require(safe_name(rel) and name == item.filename and rel not in seen, "unsafe/duplicate site path")
        seen.add(rel)
        kind = stat.S_IFMT(item.external_attr >> 16)
        require(kind in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG), "special site entry")
        if item.is_dir():
            require(item.file_size == 0, "nonempty directory")
            continue
        total += item.file_size
        require(item.file_size <= MAX_FILE and total <= MAX_SITE, "site size limit")
        result[rel] = item
    require(len(result) <= 512, "site file count limit")
    require(not any(parent.as_posix() in result for name in result
                    for parent in PurePosixPath(name).parents), "site path collision")
    return result


def read_site(z, entries, site):
    def read(name):
        return z.read(entries[name])
    build = decode(read("build.json"))
    bundle = decode(read("bundle.json"))
    require(build["stage"] == "s1-offline-candidate" and build["commit"] == BUILD
            and build["world_id"] == WORLD and build["plan_hash"] == PLAN
            and build["network"] == "offline" and build["storage"]["replicated"] == 0,
            "game identity")
    assets = build["assets"]
    legacy = {"legacy/" + k: v for k, v in build["legacy"]["files"].items()}
    require(len(assets) == 36 and len(legacy) == 8 and not (set(assets) & set(legacy)), "asset inventory")
    expected = dict(assets, **legacy)
    require(set(entries) == set(expected) | {"build.json", "bundle.json"}, "unexpected/missing site file")
    require(all(safe_name(k) and sha(read(k)) == v for k, v in expected.items()), "asset digest")
    require(bundle["world"] == WORLD and all(assets.get(k) == v for k, v in bundle["files"].items()),
            "bundle receipt mismatch")
    require(assets["manifest.bin"] == MANIFEST and assets["physics/strata_a07_controller.wasm"] == WASM,
            "frozen manifest/runtime mismatch")
    physics = decode(read("physics.json"))
    render = decode(read("render/scene.json"))
    route = decode(read("scene.json"))["route"]["checkpoints"]
    plans = [p for p in render["records"] if p["kind"] == 4]
    tiles = [p for p in render["records"] if p["kind"] == 10]
    require(len(plans) == 1 and plans[0]["sourceHash"] == PLAN and len(tiles) == 4
            and len(route) == 544 and physics["worldId"] == render["worldId"] == WORLD
            and physics["plan"]["sourceHash"] == PLAN, "004 scene scope")
    tilemap = {",".join(map(str, t["chunk"])): t["sourceHash"] for t in physics["tiles"]}
    require(len(tilemap) == 4 and tilemap == build["sourceCatalog"]
            and set(tilemap.values()) == {t["sourceHash"] for t in tiles}, "terrain provenance")
    site.mkdir(parents=True, exist_ok=False)
    for name in entries:
        target = site / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(read(name))
    return {"build": build, "site_files": len(entries),
            "site_sha256": {k: sha(read(k)) for k in sorted(entries)},
            "site_bytes": sum(x.file_size for x in entries.values()),
            "building_plans": len(plans), "terrain_chunks": len(tiles), "route_checkpoints": len(route)}


def summarize_trace(trace):
    samples = trace.get("samples", [])
    require(isinstance(samples, list) and len(samples) <= 120000, "trace limit")
    ticks = [s["tick"] for s in samples]
    require(all(type(t) is int for t in ticks) and all(a < b for a, b in zip(ticks, ticks[1:])), "trace ticks")
    feet = [s["feet"] for s in samples]
    require(all(len(p) == 3 and all(type(v) is int for v in p) for p in feet), "trace positions")
    return {"samples": len(samples), "overflow": trace.get("overflow"),
            "first_tick": ticks[0] if ticks else None, "last_tick": ticks[-1] if ticks else None,
            "max_displacement_cm": round(max((math.dist(feet[0], p) for p in feet), default=0), 3),
            "path_cm_sampled_lower_bound": round(sum(math.dist(a, b) for a, b in zip(feet, feet[1:])), 3),
            "phases": sorted({s["phase"] for s in samples}),
            "rooms": sorted({s["room"] for s in samples if s.get("room")})}


def failure_evidence(z, prefix=""):
    names = set(z.namelist())
    def load(name):
        name = prefix + name
        return decode(z.read(name)) if name in names else None
    state = load("last-state.json")
    trace = load("partial-trace.json")
    errors = load("errors.json")
    logname = prefix + "run.log"
    log = z.read(logname).decode("utf-8", "replace") if logname in names else ""
    return {"result_present": prefix + "result.json" in names,
            "state": state, "errors": errors,
            "trace": summarize_trace(trace) if trace is not None else None,
            "failure_lines": [l for l in log.splitlines() if "Timeout" in l or "AssertionError" in l
                              or "wait_for_function(" in l][-10:],
            "files": sorted(n for n in names if n.startswith(prefix) and n.endswith((".png", ".webm", "trace.zip")))}


def run(root, site, out):
    out.mkdir(parents=True, exist_ok=True)
    with open_verified(root, 15554383794) as z:
        result = read_site(z, site_entries(z), site)
        result["original_chromium"] = failure_evidence(z, "browser-chromium/")
    expected = native_expected(root / "15550447795.zip")
    (out / "gpu-native-expected.json").write_text(json.dumps(expected, indent=2, sort_keys=True) + "\n")
    result["failed_rerun"] = {}
    for browser, aid in (("chromium", 15553319700), ("firefox", 15555024424)):
        with open_verified(root, aid) as z:
            failure = failure_evidence(z)
            require(not failure["result_present"], "unexpected historical success receipt")
            result["failed_rerun"][browser] = failure
            if browser == "chromium":
                raw = z.read("gpu-audit-start.json")
                result["historical_gpu_readback"] = verify_gpu(decode(raw), expected, result["build"])
                result["historical_gpu_readback"]["audit_sha256"] = sha(raw)
                (out / "historical-gpu-audit.json").write_bytes(raw)
    result.update({"artifact": 15554383794, "regression_world_only": True,
                   "city_acceptance": "FAIL: one BuildingPlan; no multi-lot chronological district",
                   "history_adapter_fmt": "FAIL retained", "a06_visual_quality": "FAIL retained",
                   "full_route_accepted": False, "offline_accepted": False,
                   "connected_accepted": False, "E1_enabled": False})
    (out / "game-intake.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print("Verified", result["site_files"], "site files;", result["site_bytes"], "bytes;",
          result["building_plans"], "plan,", result["terrain_chunks"], "chunks;",
          result["route_checkpoints"], "route checkpoints; not a city.")


class Tests(unittest.TestCase):
    def test_names(self):
        for bad in ("../escape", "/absolute", "a/../b", "a//b", "a\\b", "C:/bad", "a/./b"):
            self.assertFalse(safe_name(bad), bad)
        self.assertTrue(safe_name("physics/strata_a07_controller.wasm"))

    def test_trace_order(self):
        a = {"tick": 1, "feet": [0, 0, 0], "phase": 1, "room": None}
        b = {"tick": 2, "feet": [30, 0, 40], "phase": 1, "room": None}
        self.assertEqual(summarize_trace({"samples": [a, b]})["max_displacement_cm"], 50)
        with self.assertRaises(ValueError):
            summarize_trace({"samples": [b, a]})

    def test_empty_trace(self):
        self.assertEqual(summarize_trace({"samples": []})["samples"], 0)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    p.add_argument("inputs", nargs="?", type=Path)
    p.add_argument("site", nargs="?", type=Path)
    p.add_argument("evidence", nargs="?", type=Path)
    args = p.parse_args()
    if args.self_test:
        unittest.main(argv=[__file__])
    else:
        require(all((args.inputs, args.site, args.evidence)), "missing inputs")
        run(args.inputs, args.site, args.evidence)
