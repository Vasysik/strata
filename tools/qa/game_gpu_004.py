"""Independent A05 native stream vs actual A02 WebGL2 audit. Frozen 004 only."""
import collections
import csv
import hashlib
import io
import json
import struct
import unittest
import zipfile
from pathlib import Path

NATIVE_ZIP = "e79beed79dbd7f0f5860160147e725444d0030b35315b3565ea49290e097bf83"
ALBEDO = "e7d79f3c0dd6214c263852108d02edd333c7d83466939719a1db496367b85070"
ROUGHNESS = "c8f1fba2d86c0c06f8a21a2a15cef78349fe5e3d21cdf6ee4cb783990710f82c"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def native_expected(path):
    with Path(path).open("rb") as f:
        need(hashlib.file_digest(f, "sha256").hexdigest() == NATIVE_ZIP, "native archive digest")
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        h = json.loads(z.read("hashes.json"))
        need(len(h) == 220 and len(names) == len(set(names)) and set(names) == set(h) | {"hashes.json"}, "native receipt coverage")
        need(all(sha(z.read(k)) == v for k, v in h.items()), "native receipt digest")
        catalog = json.loads(z.read("building/renderer-sources-native.json"))
        rows = list(csv.DictReader(io.StringIO(z.read("building/mesh-batches.csv").decode())))
        need(len(rows) == 6, "native batch count")
        batches = []
        for row in rows:
            raw = z.read("building/" + row["gpu_material"])
            count = int(row["indices"])
            need(len(raw) == count * 28 and row["kind"] in ("building", "terrain"), "native range shape")
            materials = collections.Counter()
            for v in struct.iter_unpack("<7f", raw):
                need(v[-1].is_integer() and v[-1] >= 0, "native material index")
                materials[str(int(v[-1]))] += 1
            batches.append({"kind": 4 if row["kind"] == "building" else 10,
                            "sourceHash": row["source_hash"],
                            "origin": [row["origin_x"], row["origin_y"], row["origin_z"]],
                            "count": count, "sha256": sha(raw), "materials": dict(materials)})
        return {"sourceCatalog": catalog, "batches": batches,
                "meshBytes": sum(b["count"] * 28 for b in batches),
                "albedoSha256": ALBEDO, "roughnessSha256": ROUGHNESS}


def verify_gpu(a, expected, build):
    catalog = expected["sourceCatalog"]
    need(a["backend"] == "WebGL2" and a["worldId"] == build["world_id"]
         and type(a["revision"]) is int and a["revision"] >= 0, "GPU world/backend/revision")
    need(catalog == {"worldId": build["world_id"], "planHash": build["plan_hash"], "tileHashes": build["sourceCatalog"]}
         and a["sourceCatalog"] == catalog, "nested GPU/native source catalog mismatch")
    key = lambda b: json.dumps(b, sort_keys=True, separators=(",", ":"))
    need(sorted(map(key, a["batches"])) == sorted(map(key, expected["batches"])), "GPU/native range or materials mismatch")
    need(a["meshBytes"] == expected["meshBytes"] == 1354080, "GPU/native mesh bytes")
    for field, asset in (("albedoSha256", "render/data/albedo.rgba"), ("roughnessSha256", "render/data/roughness.r8")):
        need(a[field] == expected[field] == build["assets"][asset], "GPU/A06 atlas digest mismatch")
    return {"backend": a["backend"], "sourceCatalog": catalog, "verified_ranges": len(a["batches"]),
            "mesh_bytes": a["meshBytes"], "atlas_digests": [a["albedoSha256"], a["roughnessSha256"]]}


class Tests(unittest.TestCase):
    def test_nested_catalog(self):
        world, plan, tiles = "world", "plan", {"1,2":"tile"}
        c = {"worldId":world,"planHash":plan,"tileHashes":tiles}
        e = {"sourceCatalog":c,"batches":[{"count":48360}],"meshBytes":1354080,"albedoSha256":ALBEDO,"roughnessSha256":ROUGHNESS}
        a = dict(e,backend="WebGL2",worldId=world,revision=0)
        b = {"world_id":world,"plan_hash":plan,"sourceCatalog":tiles,"assets":{"render/data/albedo.rgba":ALBEDO,"render/data/roughness.r8":ROUGHNESS}}
        self.assertEqual(verify_gpu(a,e,b)["verified_ranges"],1)
        with self.assertRaises(ValueError):
            verify_gpu(dict(a,sourceCatalog=tiles),e,b)
        with self.assertRaises(ValueError):
            verify_gpu(dict(a,batches=[{"count":48359}]),e,b)


if __name__ == "__main__":
    unittest.main()
