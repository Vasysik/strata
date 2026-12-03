"""Read-only acceptance of immutable bounded offline city packages. Not a publisher."""
import argparse
import hashlib
import json
import re
import stat
import unittest
import zipfile
from pathlib import Path, PurePosixPath

BASE = (15595213517, "092cc7ec852f0d2ed19b0b22f22dd51ddc409e7d", "1dbf80af7c78ecce5b7795f44b21b98dc50c9d0edf5b2efe5ff9c6f72748146a")
CANDIDATE = (15607579426, "5aecf9c759007342c74ac7a86eb3befd43dc2db5", "b89d8a268990774d0427d5607844be9216c7750234d90e882c914c22a3161cf7")
WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
CONTEXT = "23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70"
CITY = "d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
GRAMMAR = "8668af7ef9d259fea360f58518ab768b3a66041b75ddd24ceee9d5932c67f09d"
MAX_TOTAL = 256 * 1024 * 1024


def need(v, msg):
    if not v:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def decode(b):
    def pairs(xs):
        result = {}
        for k, v in xs:
            need(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    return json.loads(b, object_pairs_hook=pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def safe(n):
    p = PurePosixPath(n)
    return bool(n and not p.is_absolute() and p.as_posix() == n and ".." not in p.parts
                and "\\" not in n and ":" not in n and all(ord(c) >= 32 for c in n))


def load(root, spec, site=None):
    aid, head, digest = spec
    path = root / f"{aid}.zip"
    with path.open("rb") as f:
        need(hashlib.file_digest(f, "sha256").hexdigest() == digest, "archive digest")
    meta = decode((root / f"{aid}.json").read_bytes())
    need(meta["id"] == aid and not meta["expired"] and meta["digest"] == "sha256:" + digest
         and meta["workflow_run"]["head_sha"] == head, "artifact metadata")
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        names = [i.filename for i in entries]
        need(len(entries) <= 3000 and len(set(names)) == len(names)
             and sum(i.file_size for i in entries) <= MAX_TOTAL, "archive limits")
        need(all(safe(i.filename) and i.orig_filename == i.filename and not i.is_dir()
                 and stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG)
                 and i.file_size <= 64 * 1024 * 1024 for i in entries), "unsafe archive entry")
        build = decode(z.read("build.json"))
        assets = build["assets"]
        need(set(names) == set(assets) | {"build.json"} and len(assets) == 751, "complete site closure")
        need(all(sha(z.read(k)) == h for k, h in assets.items()), "asset integrity")
        need(build["commit"] == head and build["stage"] == "dev-city-offline"
             and build["canonicalWorld"] is False and build["network"] == "offline"
             and build["contextId"] == CONTEXT and build["sourceWorld"] == WORLD
             and build["citySha256"] == CITY and build["grammarSha256"] == GRAMMAR
             and build["actualBuildingPlans"] == 63, "immutable city identity")
        scene = decode(z.read("scene.json"))
        catalog = decode(z.read("city-catalog.json"))
        need(scene["contextId"] == catalog["contextId"] == CONTEXT
             and scene["sourceWorld"] == catalog["sourceWorld"] == WORLD
             and scene["citySha256"] == catalog["citySha256"] == CITY
             and scene["canonicalWorld"] is False and catalog["canonicalWorld"] is False
             and sha(z.read("history.json")) == CITY and sha(z.read("grammar.txt")) == GRAMMAR
             and sha(z.read("city-catalog.json")) == scene["catalogSha256"]
             and sha(b"STRATA/world/C1\0" + z.read("dev-manifest.bin")) == CONTEXT, "scene provenance")
        plans = catalog["plans"]
        bindings = decode(z.read("materials/plan-bindings.json"))
        need(len(plans) == len(bindings["bindings"]) == 63
             and bindings["contextId"] == CONTEXT and bindings["sourceCitySha256"] == CITY
             and bindings["canonicalWorld"] is False, "plan/material closure")
        for parcel, p in plans.items():
            need(re.fullmatch("[0-9a-f]{64}", parcel), "parcel ID")
            prefix = "city-buildings/" + parcel + "/"
            need(assets[prefix + "plan.dev"] == p["planSha256"]
                 and assets[prefix + "colliders.pack"] == p["colliderSha256"]
                 and len(p["meshes"]) == 2, "plan/collider receipt")
            for m in p["meshes"]:
                need(safe(m["file"]) and assets[prefix + m["file"]] == m["rawSha256"], "mesh receipt")
            binding = bindings["bindings"][p["sourceHash"]]
            need(binding["parcel"] == parcel and binding["sourceBuilding"] == p["sourceBuilding"]
                 and binding["construction"] == p["construction"] and binding["stateEvent"] == p["stateEvent"]
                 and assets["materials/lots/" + parcel + "/albedo.rgba"] == binding["albedoSha256"]
                 and assets["materials/lots/" + parcel + "/roughness.r8"] == binding["roughnessSha256"], "material binding")
        html = z.read("index.html").decode()
        source = z.read("city-source.mjs").decode()
        transport = scene.get("transport")
        version = build.get("version")
        result = {"artifact": aid, "head": head, "zip_sha256": digest, "build_sha256": sha(z.read("build.json")),
                  "asset_count": len(assets), "uncompressed_bytes": sum(i.file_size for i in entries),
                  "archive_bytes": path.stat().st_size, "context": CONTEXT, "source_world": WORLD,
                  "city": CITY, "grammar": GRAMMAR, "plan_count": len(plans),
                  "transport_in_package": bool(transport), "far_architecture_transport_gated": "if(transport){const far=" in source,
                  "atlas_legacy_grid_only": "Только посещённые клетки" in html,
                  "version": version, "release_metadata_present": bool(version and build.get("release")),
                  "claims": {"canonicalWorld": False, "network": "offline"},
                  "source_artifacts": build["sourceArtifacts"], "source_commits": build["sourceCommits"]}
        if site is not None:
            site.mkdir(parents=True, exist_ok=False)
            for n in names:
                dest = site / n
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read(n))
        return result, assets


def main(root, site, out):
    out.mkdir(parents=True, exist_ok=True)
    b, old = load(root, BASE)
    c, new = load(root, CANDIDATE, site)
    changed = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
    allowed = {"city-runtime.mjs", "city-source.mjs", "district-stream.mjs", "s1-app.mjs"}
    need(set(changed) == allowed, "unexpected successor asset changes")
    result = {"baseline": b, "candidate": c, "changed_assets": changed,
              "unchanged_assets": len(old) - len(changed), "immutable_semantics": True,
              "release_scope": "bounded offline 0.1 preview, not STRATA 1.0",
              "gates": {"byte_integrity": "PASS", "same_semantic_context": "PASS",
                        "release_identity_and_disclosures": "BLOCKED: version/changelog/limitations missing",
                        "visible_city": "BLOCKED: far branch gated on missing transport package",
                        "top_down_atlas": "NOT INCLUDED: visited-cell grid only",
                        "owner_pages_release": "PENDING: no publication artifact",
                        "signed_note_route": "PENDING independent exact final candidate receipt",
                        "strict_004_history": "FAIL retained, not waived"},
              "full_1_0": {"30_minute_route": "OPEN", "hardware_performance": "OPEN",
                          "mobile": "OPEN", "federation": "OPEN", "new_semantics": "SEPARATE"},
              "publication_authorized": False, "release_accepted": False}
    (out / "release-intake.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2))


class Tests(unittest.TestCase):
    def test_paths(self):
        for bad in ("../escape", "/root", "a//b", "a/../b", "a\\b", "C:/bad", "a/./b"):
            self.assertFalse(safe(bad))
        self.assertTrue(safe("render/strata_a02.wasm"))

    def test_json_duplicate(self):
        with self.assertRaises(ValueError):
            decode(b'{"x":1,"x":2}')
        with self.assertRaises(ValueError):
            decode(b'{"x":NaN}')


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    p.add_argument("inputs", nargs="?", type=Path)
    p.add_argument("site", nargs="?", type=Path)
    p.add_argument("evidence", nargs="?", type=Path)
    a = p.parse_args()
    if a.self_test:
        unittest.main(argv=[__file__])
    else:
        main(a.inputs, a.site, a.evidence)
