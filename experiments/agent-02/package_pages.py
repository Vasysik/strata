#!/usr/bin/env python3
"""Build a relocatable Pages payload from the real Cargo WASM, without deploying."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
args = parser.parse_args()
out = args.output.resolve()
if out == root or root in out.parents and out.name != "dist":
    raise SystemExit("Use a separate output directory or local dist")
subprocess.run(
    ["cargo", "build", "--locked", "--release", "--target", "wasm32-unknown-unknown"],
    cwd=root, check=True,
)
wasm = root / "target/wasm32-unknown-unknown/release/strata_a02.wasm"
out.mkdir(parents=True, exist_ok=True)
for path in [root / "index.html", root / "renderer.js", root / "records.mjs", root / "demo.mjs", wasm]:
    shutil.copyfile(path, out / path.name)
manifest = {
    "source": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
    "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
              [out / "index.html", out / "renderer.js", out / "records.mjs", out / "demo.mjs", out / wasm.name]},
    "scope": "A02 synthetic fixture; no historical world or physics",
}
(out / "build.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(out)
