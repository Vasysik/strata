#!/usr/bin/env python3
"""Read-only A00 independent source/lock review; never generates a WorldId."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess

ROLES = {"strata-" + n for n in (
    "core", "math", "world", "web", "terrain", "history", "architecture", "decay"
)}
PARAMS = "docs/coordination/S1-PARAMS-v1.txt"
C1 = "docs/coordination/C1.md"
FROZEN = {
    PARAMS: "e02c56581a67a0f9c429ceb3326ab576c57cf5490c9be15e644a8d8afb5425a5",
    C1: "77a54d845e441b499ee90db845886873c0490494c937996681b5acbfb19941b6",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def run(root, *args):
    return subprocess.check_output(args, cwd=root)


def relpath(root, name):
    p = PurePosixPath(name)
    require(not p.is_absolute() and ".." not in p.parts and str(p) == name,
            f"invalid path: {name}")
    f = root / name
    require(f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(root),
            f"missing or unsafe file: {name}")
    return f


def verify_bytes(root, objects, pins, raw, head):
    require(run(root, "git", "rev-parse", "HEAD").decode().strip() == head,
            "staged HEAD mismatch")
    policy = pins["source_policy"]
    require(sha256(raw) == policy["inventory_sha256"], "inventory digest mismatch")
    rows = list(csv.DictReader(io.StringIO(raw.decode("ascii")), delimiter="\t"))
    paths = [r["path"] for r in rows]
    require(len(rows) == policy["inventory_count"] and paths == sorted(set(paths)),
            "inventory count/order/duplicate mismatch")
    for r in rows:
        p, owner, origin = r["path"], r["owner"], r["origin_commit"]
        require(origin == pins["agents"][owner]["sha"], f"origin pin mismatch: {p}")
        require(any(p == x or p.startswith(x + "/") for x in pins["owner_paths"][owner]),
                f"owner path mismatch: {p}")
        data = relpath(root, p).read_bytes()
        require(sha256(data) == r["sha256"] and blob(data) == r["git_blob_sha1"],
                f"byte digest mismatch: {p}")
        require(data == run(root, "git", "show", f"{head}:{p}"), f"dirty source: {p}")
        require(data == run(objects, "git", "show", f"{origin}:{p}"),
                f"origin bytes mismatch: {p}")
    for p, digest in FROZEN.items():
        require(p in paths and sha256(relpath(root, p).read_bytes()) == digest,
                f"frozen C1/parameters changed: {p}")
    return set(paths)


def inspect_metadata(data, root, paths, semantic, main=True):
    require(data.get("resolve") is not None, "full Cargo metadata required (not --no-deps)")
    require(Path(data["workspace_root"]).resolve().is_relative_to(root), "foreign workspace")
    packages = {p["id"]: p for p in data["packages"]}
    nodes = {n["id"]: n for n in data["resolve"]["nodes"]}
    members = {packages[i]["name"] for i in data["workspace_members"]}
    if main:
        require(members == ROLES, f"unexpected root workspace members: {sorted(members)}")
    graph = {}
    for i, n in nodes.items():
        require(i in packages, f"missing package metadata: {i}")
        graph[i] = {d["pkg"] for d in n["deps"]}
        p = packages[i]
        if p.get("source") is not None:
            continue
        manifest = Path(p["manifest_path"]).resolve().relative_to(root)
        folder = manifest.parent
        require(str(manifest) in paths, f"unreviewed local manifest: {manifest}")
        tracked = run(root, "git", "ls-files", "-z", "--", str(folder / "src")).decode().split("\0")
        required = {str(manifest), *(x for x in tracked if x)}
        required.update(str(Path(t["src_path"]).resolve().relative_to(root))
                        for t in p["targets"] if "lib" in t["kind"] or "custom-build" in t["kind"])
        require(required <= paths, f"local crate inputs omitted: {sorted(required - paths)}")
        if main and p["name"] in ROLES - {"strata-web"}:
            canonical = {x for x in required if "/src/bin/" not in x}
            require(canonical <= semantic, f"semantic inputs omitted: {sorted(canonical - semantic)}")
    # Cargo has already validated feature/target resolution. Report the exact graph.
    return {"members": sorted(members), "packages": len(packages),
            "edges": sorted((packages[i]["name"], packages[d]["name"])
                            for i, ds in graph.items() for d in ds)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("objects", type=Path, help="Git repository containing exact origin commits")
    p.add_argument("pins", type=Path)
    p.add_argument("inventory", type=Path)
    p.add_argument("semantic_list", type=Path)
    p.add_argument("head", help="exact disposable assembled commit")
    p.add_argument("--harness", action="append", default=[])
    args = p.parse_args()
    root = args.root.resolve()
    pins = json.loads(args.pins.read_text())
    paths = verify_bytes(root, args.objects.resolve(), pins, args.inventory.read_bytes(), args.head)
    seq = args.semantic_list.read_text().splitlines()
    semantic = set(seq)
    require(seq == sorted(semantic) and semantic <= paths, "invalid semantic list")
    require({"Cargo.toml", "Cargo.lock", "rust-toolchain.toml", C1, PARAMS} <= semantic,
            "missing mandatory semantic inputs")
    require(pins["toolchain"] == "1.85.1", "toolchain changed")
    results = []
    for manifest in ["Cargo.toml", *args.harness]:
        relpath(root, manifest)
        data = json.loads(run(root, "cargo", "+1.85.1", "metadata", "--locked",
                              "--format-version", "1", "--manifest-path", manifest))
        results.append(inspect_metadata(data, root, paths, semantic, manifest == "Cargo.toml"))
    verify_bytes(root, args.objects.resolve(), pins, args.inventory.read_bytes(), args.head)
    print(json.dumps({"head": args.head, "source_rows": len(paths),
                      "semantic_paths": len(semantic), "graphs": results}, indent=2))


if __name__ == "__main__":
    main()
