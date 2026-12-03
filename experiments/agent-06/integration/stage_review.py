"""Stage unmodified A02 renderer and actual S1 producer records for A11."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("a02_checkout",type=Path)
    p.add_argument("package",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--expected-sha",required=True)
    p.add_argument("--a02-package",type=Path,required=True,
                   help="actual A02 stage_s1.py output with independent A05 batch catalog")
    a=p.parse_args()
    checkout=a.a02_checkout.resolve()
    sha=subprocess.check_output(["git","-C",str(checkout),"rev-parse","HEAD"],text=True).strip()
    if sha!=a.expected_sha or subprocess.check_output(
        ["git","-C",str(checkout),"status","--porcelain","--untracked-files=no"],text=True).strip():
        raise ValueError("A02 checkout must be clean and pinned to reviewed SHA")
    source=checkout/"experiments/agent-02"
    # Reuse A02's producer-verified staging, not an independently chosen tile set.
    staged=a.a02_package.resolve()
    build=json.loads((staged/"build.json").read_text())
    for name in ("renderer.js","records.mjs","scene.json","strata_a02.wasm"):
        raw=(staged/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=build["files"][name]:
            raise ValueError("A02 staged file hash mismatch: "+name)
        if name.endswith((".js",".mjs")) and raw!=(source/name).read_bytes():
            raise ValueError("A02 staged source differs from pinned checkout: "+name)
    scene=json.loads((staged/"scene.json").read_text())
    review=json.loads((a.package/"review.json").read_text())
    meta=json.loads((a.package/"material-atlas.json").read_text())
    if (scene["worldId"]!=meta["world"] or build["worldId"]!=meta["world"]
            or build["buildingSource"]!=meta["source_hash"]
            or scene["atlas"]["sourceHash"]!=meta["source_hash"]):
        raise ValueError("A02/A06 world or plan mismatch")
    if (scene["atlas"]["albedoSha256"]!=meta["albedo"]["sha256"]
            or scene["atlas"]["roughnessSha256"]!=meta["roughness"]["sha256"]):
        raise ValueError("A02/A06 texture digest mismatch")
    def record_set(root, entries):
        result={}
        for entry in entries:
            path=(root/entry["path"]).resolve()
            if not path.is_relative_to(root.resolve()):
                raise ValueError("record path escapes root")
            raw=path.read_bytes()
            if len(raw)>8_000_000:
                raise ValueError("record byte limit")
            key=(entry["kind"],entry["sourceHash"])
            if key in result:
                raise ValueError("duplicate source record")
            result[key]=hashlib.sha256(raw).hexdigest()
        return result
    if record_set(staged,scene["records"])!=record_set(a.package,review["records"]):
        raise ValueError("A02/A06 record sets or exact bytes differ")
    if (staged/scene["manifest"]).read_bytes()!=(a.package/"manifest.bin").read_bytes():
        raise ValueError("A02/A06 manifest bytes differ")
    for key in ("albedo","roughness"):
        raw=(staged/scene["atlas"][key]).read_bytes()
        if raw!=(a.package/meta[key]["path"]).read_bytes() or hashlib.sha256(raw).hexdigest()!=meta[key]["sha256"]:
            raise ValueError("A02/A06 actual atlas bytes differ: "+key)
    acoustic=(a.package/"acoustics.json").read_bytes()
    if hashlib.sha256(acoustic).hexdigest()!=meta["acoustics"]["sha256"]:
        raise ValueError("A06 acoustic digest mismatch")
    acoustic_meta=json.loads(acoustic)
    if any(acoustic_meta[k]!=meta[k] for k in ("world","building","source_hash")):
        raise ValueError("A06 acoustic source mismatch")
    if not scene.get("expectedBatches"):
        raise ValueError("missing independent A05 GPU batch catalog")
    review["expectedBatches"]=scene["expectedBatches"]
    review["a02_scene_sha256"]=build["files"]["scene.json"]
    review["sourceCatalog"]=dict(worldId=meta["world"],planHash=meta["source_hash"],
        tileHashes={f'{int(x["origin"][0])//10000},{int(x["origin"][2])//10000}':x["sourceHash"]
                    for x in scene["expectedBatches"] if x["kind"]==10})
    if a.out.exists():
        raise ValueError("review output must be a new directory")
    a.out.mkdir(parents=True)
    for name in ("material-atlas.json","review.json","manifest.bin","albedo.rgba",
                 "roughness.r8","acoustics.json","a02_materials.mjs"):
        shutil.copyfile(a.package/name,a.out/name)
    shutil.copytree(a.package/"records",a.out/"records")
    for name in ("renderer.js","records.mjs","strata_a02.wasm"):
        shutil.copyfile(staged/name,a.out/name)
    (a.out/"review.json").write_text(json.dumps(review,indent=2)+"\n")
    shutil.copyfile(HERE/"review.html",a.out/"index.html")
    shutil.copyfile(HERE/"review.mjs",a.out/"review.mjs")
    artifacts={path.relative_to(a.out).as_posix():hashlib.sha256(path.read_bytes()).hexdigest()
               for path in sorted(a.out.rglob("*")) if path.is_file()}
    (a.out/"review-build.json").write_text(json.dumps({"a02_sha":sha,"sha256":artifacts},indent=2))
    print("A02 + A06 review package, not publicly deployed:",a.out)


if __name__=="__main__":
    main()
