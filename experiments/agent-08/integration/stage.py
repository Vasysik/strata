"""Stage exact reviewed upstream checkouts; never writes other branches."""
import argparse
import pathlib
import shutil
import re
import subprocess
import os

HERE = pathlib.Path(__file__).resolve().parent
PINS = {
    "A01": "b10d1cf283fc936ee3e3c2b36e004a495b2fd455",
    "A07": "f8aee56bf7686a0b277de67567821b6c39860531",
    "A09": "eb5dce26048a5244f3135b7b0ac47738c75f62ea",
}
p = argparse.ArgumentParser()
for name in PINS:
    p.add_argument("--" + name.lower(), required=True, type=pathlib.Path)
p.add_argument("--out", required=True, type=pathlib.Path)
args = p.parse_args()
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)
(out / "src").mkdir()
(out / "src/bin").mkdir()
manifest = (HERE / "Cargo.toml.in").read_text()
for name, sha in PINS.items():
    path = getattr(args, name.lower()).resolve()
    actual = subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
    if actual != sha:
        raise SystemExit(f"{name}: expected {sha}, got {actual}")
    if subprocess.check_output(["git", "-C", str(path), "status", "--porcelain", "--untracked-files=no"], text=True).strip():
        raise SystemExit(f"{name}: checkout has tracked modifications")
    if any(c in str(path) for c in ('"', "\\", "\n")):
        raise SystemExit("unsupported path")
    manifest = manifest.replace("@" + name + "@", str(path))
(out / "Cargo.toml").write_text(manifest)
shutil.copyfile(HERE / "lib.rs", out / "src/lib.rs")
shutil.copyfile(HERE / "e1-storage.rs", out / "src/bin/e1-storage.rs")
fixture = args.a01.resolve() / "experiments/agent-01/fixtures/vectors.txt"
hexline = next(line[9:] for line in fixture.read_text().splitlines() if line.startswith("manifest="))
if len(bytes.fromhex(hexline)) != 160:
    raise SystemExit("unexpected manifest length")
(out / "manifest.hex").write_text(hexline + "\n")
# Exact signed fixture from A09's independent golden-vector test.
source = (args.a09.resolve() / "experiments/agent-09/tests/c1.rs").read_text()
golden = source.split("fn golden_signed_vector()", 1)[1].split("#[test]", 1)[0]
body = golden.split("let frame = hex(concat!(", 1)[1].split("));", 1)[0]
frame = bytes.fromhex("".join(re.findall(r'"([0-9a-f]+)"', body)))
if len(frame) != 262:
    raise SystemExit("unexpected A09 golden frame length")
(out / "event.stse").write_bytes(frame)
# Actual independently verified alternate signature from A09's test.
alternate_test = source.split("fn same_unsigned_id_alternate_valid_signature()", 1)[1].split("#[test]", 1)[0]
sig = bytes.fromhex("".join(re.findall(r'"([0-9a-f]+)"', alternate_test.split("alternate.extend(hex(concat!(", 1)[1].split(")));", 1)[0])))
assert len(sig) == 64
alternate = frame[:-64] + sig
assert frame < alternate
(out / "alternate.stse").write_bytes(alternate)
env = dict(os.environ, A08_MANIFEST_HEX=str(out / "manifest.hex"),
           A08_POSE_JSON=str(out / "a07-pose.json"),
           A08_EVENT_FILE=str(out / "event.stse"))
# Candidate integration lock must be captured by CI and reviewed before production.
subprocess.run(["cargo", "+1.85.1", "generate-lockfile"], cwd=out, env=env, check=True)
subprocess.run(["cargo", "+1.85.1", "test", "--locked"], cwd=out, env=env, check=True)
subprocess.run(["cargo", "+1.85.1", "build", "--locked", "--bin", "e1-storage"], cwd=out, env=env, check=True)
subprocess.run(["cargo", "+1.85.1", "build", "--locked", "--release", "--lib",
                "--target", "wasm32-unknown-unknown"], cwd=out, env=env, check=True)

# Build the actual A09 locked WASM separately; no copied crypto implementation.
a09 = args.a09.resolve() / "experiments/agent-09"
a09_target = out / "a09-target"
subprocess.run(["cargo", "+1.85.1", "build", "--locked", "--release", "--lib",
                "--target", "wasm32-unknown-unknown"], cwd=a09,
               env=dict(env, CARGO_TARGET_DIR=str(a09_target)), check=True)
shutil.copyfile(a09_target / "wasm32-unknown-unknown/release/strata_a09_signed_log.wasm",
                out / "a09-proof.wasm")
shutil.copyfile(a09 / "web/outbox.mjs", out / "a09-outbox.mjs")
