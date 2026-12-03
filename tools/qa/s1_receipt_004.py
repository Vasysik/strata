"""Read-only S1-004 continuation intake. No generator, WASM or producer code execution."""
import argparse
import collections
import hashlib
import io
import json
import re
import stat
import unittest
import zipfile
from pathlib import Path, PurePosixPath

WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
RUNTIME = "4ac9fbedb9dda0d44d030525a0b390267f3db0e2"
REVIEW = "d170c3d982b5c22326782281a9d6778239858716"
SPECS = {
    15549667377: (46765808070, "6a802793bc8a2a28e705161524609e36ff71d2ee", "18c8ee70a47a4157d58a4aad0f99053408b01315e8b8328c5ddecfe82dc37c1f"),
    15550447795: (46767684477, "206d6ba76b5dacaf5fa7be7560558e53448639bb", "e79beed79dbd7f0f5860160147e725444d0030b35315b3565ea49290e097bf83"),
    15551618915: (46770711414, RUNTIME, "b05734ba2a207e42fcccf5bbffa46a4f14cf4ada993681d2f59a7ea2ab236c2e"),
}
MAX_BYTES = 512 * 1024 * 1024


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def decode(data):
    return json.loads(data, object_pairs_hook=unique_object)


def inventory(archive):
    """No extraction; reject unsafe paths, special entries and bounded-size violations."""
    result = {}
    seen = set()
    total = 0
    infos = archive.infolist()
    require(len(infos) <= 20000, "too many ZIP entries")
    for item in infos:
        name = item.orig_filename
        bare = name.rstrip("/")
        path = PurePosixPath(bare)
        require(name == item.filename and bare and not path.is_absolute()
                and str(path) == bare and all(p not in ("", ".", "..") for p in path.parts)
                and "\\" not in bare and ":" not in bare and "\x00" not in name
                and all(ord(c) >= 32 for c in name), "unsafe ZIP name: " + repr(name))
        require(bare not in seen, "duplicate ZIP path: " + bare)
        seen.add(bare)
        kind = stat.S_IFMT(item.external_attr >> 16)
        require(kind in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG),
                "special ZIP entry: " + bare)
        if item.is_dir():
            require(item.file_size == 0, "nonempty directory entry")
            continue
        total += item.file_size
        require(total <= MAX_BYTES and item.file_size <= MAX_BYTES, "ZIP size budget")
        digest = hashlib.sha256()
        with archive.open(item) as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(chunk)
        result[bare] = digest.hexdigest()
    require(not any(parent.as_posix() in result for name in result
                    for parent in PurePosixPath(name).parents), "file/directory collision")
    return result


def receipt(archive, files, count, expected):
    require(files.get("hashes.json") == expected, "wrong finalized receipt")
    records = decode(archive.read("hashes.json"))
    require(len(records) == count and set(files) == set(records) | {"hashes.json"},
            "receipt coverage mismatch")
    require(all(files[k] == v for k, v in records.items()), "receipt digest mismatch")
    return records


def folder(files, name):
    return {k: v for k, v in files.items() if k.startswith(name + "/")}


def check_inputs(root, out, review_file):
    review = decode(review_file.read_bytes())
    require(review["candidate"] == "s1-stabilization-004" and review["world_id"] == WORLD
            and review["semantic_count"] == 49 and review["E1_enabled"] is False
            and review["semantic_list_sha256"] == "c04f2fbfd95a842c993556778f99c79b25c6639309f71ac0921392e034e5ee8e",
            "A00 world closure mismatch")
    runtime = review["physics_runtime_review"]["approved_gate_revision"]
    require(review["physics_runtime_review"]["approved_runtime"] == RUNTIME
            and runtime["commit"] == RUNTIME and runtime["world_id"] == WORLD
            and runtime["original_inventory_unchanged"] is True
            and runtime["artifact"] == 15551618915 and runtime["strict_run"] == 46770711414
            and runtime["strict_job"] == 143083156676
            and runtime["artifact_zip_sha256"] == SPECS[15551618915][2],
            "A00 exact runtime approval mismatch")
    require(all(runtime[k] is True for k in ("strict_fmt", "strict_clippy", "locked_native",
                "wasm_debug_release", "native_route", "node_wasm_route", "chromium_route"))
            and runtime["native_tests"] == 16 and runtime["checkpoint_count"] == 544
            and runtime["ticks"] == 9328 and runtime["recoveries"] == runtime["dropped_events"] == 0,
            "approved route metrics mismatch")
    archives = {}
    files = {}
    try:
        for aid, (run, head, digest) in SPECS.items():
            meta = decode((root / (str(aid) + ".json")).read_bytes())
            require(meta["id"] == aid and not meta["expired"]
                    and meta["digest"] == "sha256:" + digest
                    and meta["workflow_run"]["id"] == run
                    and meta["workflow_run"]["head_sha"] == head, "artifact metadata mismatch")
            path = root / (str(aid) + ".zip")
            require(path.stat().st_size <= 64 * 1024 * 1024, "compressed size budget")
            with path.open("rb") as f:
                require(hashlib.file_digest(f, "sha256").hexdigest() == digest, "ZIP digest mismatch")
            archives[aid] = zipfile.ZipFile(path)
            files[aid] = inventory(archives[aid])
        g, p, a = (archives[i] for i in SPECS)
        gf, pf, af = (files[i] for i in SPECS)
        receipt(g, gf, 240, "52ff06c81fc809236ccc3ba14ed47b36f5324b56b846fb3c30c35f87c0ef7a21")
        receipt(p, pf, 220, "a9b7b48ea17513cc7f5477338b644af08a4e90ab169227f19d714415ded04f45")
        for name in ("genesis", "natural", "history", "terrain", "building", "engineering-execution"):
            require(folder(gf, name) and folder(gf, name) == folder(pf, name), "upstream bytes differ: " + name)
        require(p.read("genesis/world-id.txt").decode().strip() == WORLD, "WorldId differs")
        expected_building = review["building_evidence"]
        for path, key in (("building.c1", "sha256"), ("physics-scene.json", "scene_sha256"),
                          ("renderer-sources-native.json", "native_catalog_sha256"), ("route.json", "route_sha256")):
            require(pf.get("building/" + path) == expected_building[key], "building digest mismatch: " + path)
        old = decode(p.read("gates.json"))
        require(old["history"]["status"] == "fail" and old["history-data"]["strict"]["adapter-fmt"] == "1"
                and old["building-canonical"]["status"] == "pass" and old["building-route"]["status"] == "fail"
                and p.read("building/s1-status.txt") == b"FAIL: Bounds\n", "historical gates changed")
        require(a.read("source.txt").decode().strip() == RUNTIME, "physics source mismatch")
        for path in ("native-exit.txt", "wasm-exit.txt", "chromium-exit.txt"):
            require(a.read(path).strip() == b"0", "physics exit failed: " + path)
        for path, key in (
            ("scene.as07", "packet_sha256"),
            ("physics-site/strata_a07_controller.wasm", "wasm_sha256"),
            ("native/a07-trace.csv", "native_trace_sha256"),
            ("native/contact-events.csv", "native_contact_events_sha256"),
            ("wasm/a07-s1-route.csv", "node_chromium_trace_sha256"),
            ("chromium/a07-s1-route.csv", "node_chromium_trace_sha256"),
        ):
            require(af.get(path) == runtime[key], "physics digest mismatch: " + path)
        require(af["native/renderer-sources-native.json"] == pf["building/renderer-sources-native.json"],
                "CPU catalog differs")
        for mode in ("wasm", "chromium"):
            result = decode(a.read(mode + "/a07-s1-result.json"))
            require(result["ok"] is True and result["reached"] == 544 and result["worldId"] == WORLD
                    and result["sourceHash"] == expected_building["c1_hash"], "route result mismatch: " + mode)
        route = decode(p.read("building/route.json"))
        require(dict(collections.Counter(row["phase"] for row in route)) == runtime["phase_checkpoints"],
                "route phase counts mismatch")
        out.mkdir(parents=True, exist_ok=True)
        (out / "historical-gates.json").write_bytes(p.read("gates.json"))
        (out / "strict-history-adapter-fmt.log").write_bytes(p.read("history/diagnostics/adapter-fmt.log"))
        state = {
            "candidate": review["candidate"], "world_id": WORLD, "parcel_id": expected_building["parcel_id"],
            "building_c1_hash": expected_building["c1_hash"], "review_ref": REVIEW,
            "review_sha256": sha(review_file.read_bytes()), "runtime": RUNTIME,
            "archives": {str(aid): {"run": SPECS[aid][0], "head": SPECS[aid][1],
                                   "zip_sha256": SPECS[aid][2], "files": files[aid]} for aid in SPECS},
            "handoff": {
                "canonical": {"artifact": 15550447795, "folders": ["genesis", "natural", "history", "terrain", "building"]},
                "runtime": {"artifact": 15551618915, "wasm": "physics-site/strata_a07_controller.wasm",
                            "native_trace": "native/a07-trace.csv", "contacts": "native/contact-events.csv",
                            "native_status": "native/route-status.txt", "node_trace": "wasm/a07-s1-route.csv",
                            "chromium_trace": "chromium/a07-s1-route.csv"},
            },
            "gates": {
                "frozen_inputs": "pass", "approved_physics_evidence": "pass",
                "physical_route_scope": "CPU catalog only, reused exact independently approved result",
                "historical_route": "fail (Bounds, superseded only by exact A07 runtime)",
                "strict_history_adapter_fmt": "fail",
                "a03_a04_a05_visual_packages": "pending independent producer receipts",
                "a06_materials": "pending", "a02_gpu_readback": "pending",
                "a10_composed_browser": "pending", "world_preview_publication": "not authorized",
                "executor_review": "pending separate A00 approval"
            },
            "offline_accepted": False, "connected_accepted": False, "E1_enabled": False,
        }
        (out / "continuation-receipt.json").write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
        print("Exact frozen receipts and A07 runtime verified; strict history FAIL; downstream pending.")
    finally:
        for archive in archives.values():
            archive.close()


class IntakeTests(unittest.TestCase):
    def archive(self, entries):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as z:
            for name, value in entries:
                z.writestr(name, value)
        return zipfile.ZipFile(data)

    def test_receipt(self):
        raw = json.dumps({"a": sha(b"ok")}).encode()
        with self.archive([("a", b"ok"), ("hashes.json", raw)]) as z:
            self.assertEqual(receipt(z, inventory(z), 1, sha(raw)), {"a": sha(b"ok")})
        with self.archive([("a", b"changed"), ("hashes.json", raw)]) as z:
            with self.assertRaises(ValueError):
                receipt(z, inventory(z), 1, sha(raw))

    def test_unsafe(self):
        for name in ("../escape", "/absolute", "a/../b", "a//b", "a\\b", "C:/bad"):
            with self.subTest(name=name), self.archive([(name, b"x")]) as z:
                with self.assertRaises(ValueError):
                    inventory(z)

    def test_collision(self):
        with self.archive([("a", b"x"), ("a/b", b"y")]) as z:
            with self.assertRaises(ValueError):
                inventory(z)

    def test_duplicate_json(self):
        with self.assertRaises(ValueError):
            decode(b'{"x":1,"x":2}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("inputs", nargs="?", type=Path)
    parser.add_argument("evidence", nargs="?", type=Path)
    parser.add_argument("review", nargs="?", type=Path)
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=[__file__])
    else:
        require(all((args.inputs, args.evidence, args.review)), "missing intake paths")
        check_inputs(args.inputs, args.evidence, args.review)
