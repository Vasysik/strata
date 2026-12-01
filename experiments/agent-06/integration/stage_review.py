"""Stage unmodified A02 renderer and actual S1 producer records for A11."""
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("a02_checkout",type=Path)
    p.add_argument("package",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--expected-sha",required=True)
    a=p.parse_args()
    checkout=a.a02_checkout.resolve()
    sha=subprocess.check_output(["git","-C",str(checkout),"rev-parse","HEAD"],text=True).strip()
    if sha!=a.expected_sha or subprocess.check_output(
        ["git","-C",str(checkout),"status","--porcelain","--untracked-files=no"],text=True).strip():
        raise ValueError("A02 checkout must be clean and pinned to reviewed SHA")
    source=checkout/"experiments/agent-02"
    if a.out.exists():
        raise ValueError("review output must be a new directory")
    a.out.mkdir(parents=True)
    for name in ("material-atlas.json","review.json","manifest.bin","albedo.rgba",
                 "roughness.r8","acoustics.json","a02_materials.mjs"):
        shutil.copyfile(a.package/name,a.out/name)
    shutil.copytree(a.package/"records",a.out/"records")
    for name in ("renderer.js","records.mjs"):
        shutil.copyfile(source/name,a.out/name)
    with tempfile.TemporaryDirectory() as target:
        subprocess.run(["cargo","+1.85.1","build","--locked","--release",
            "--target","wasm32-unknown-unknown","--target-dir",target,
            "--manifest-path",str(source/"Cargo.toml")],check=True)
        shutil.copyfile(Path(target)/"wasm32-unknown-unknown/release/strata_a02.wasm",
                        a.out/"strata_a02.wasm")
    shutil.copyfile(HERE/"review.html",a.out/"index.html")
    shutil.copyfile(HERE/"review.mjs",a.out/"review.mjs")
    artifacts={name:hashlib.sha256((a.out/name).read_bytes()).hexdigest() for name in
               ("renderer.js","records.mjs","strata_a02.wasm","material-atlas.json","review.json")}
    (a.out/"review-build.json").write_text(json.dumps({"a02_sha":sha,"sha256":artifacts},indent=2))
    print("A02 + A06 review package, not publicly deployed:",a.out)


if __name__=="__main__":
    main()
