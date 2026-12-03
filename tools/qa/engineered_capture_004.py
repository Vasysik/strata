"""Only replace the four scratch Cargo path values with real paths. Keep original tests and export."""
import difflib, hashlib, json, os, subprocess, sys, tempfile, tomllib
from pathlib import Path
if sys.argv[1]=="--rewrite":
    work, audit=map(Path,sys.argv[2:])
    manifest=work/"Cargo.toml"
    before=manifest.read_text()
    after=before
    paths=("a01/crates/strata-core","a01/crates/strata-math","a01/crates/strata-world","a03/experiments/agent-03")
    resolved={}
    for path in paths:
        old=json.dumps(path)
        assert after.count(old)==1
        real=str((work/path).resolve(strict=True))
        resolved[path]=real
        after=after.replace(old,json.dumps(real))
    expected=tomllib.loads(before)
    for item in expected["dependencies"].values():item["path"]=resolved[item["path"]]
    assert tomllib.loads(after)==expected
    manifest.write_text(after)
    (audit/"scratch-original.toml").write_text(before)
    (audit/"scratch-resolved.toml").write_text(after)
    (audit/"resolved-paths.json").write_text(json.dumps(resolved,indent=2))
    sys.exit(0)
a01,manifest,generator,params,handoff,out,audit=map(lambda p:Path(p).resolve(),sys.argv[1:])
src=Path(os.environ["S1_ASSEMBLED_ROOT"]).resolve()
here=src/"experiments/agent-03/integration"
audit.mkdir(parents=True,exist_ok=False)
original=here/"check.sh"
raw=original.read_bytes()
assert hashlib.sha256(raw).hexdigest() in generator.read_text()
assert hashlib.sha256((here/"Cargo.toml.in").read_bytes()).hexdigest() in generator.read_text()
assert hashlib.sha256((here/"Cargo.lock.in").read_bytes()).hexdigest() in generator.read_text()
script=raw.decode()
old='here="$(cd "$(dirname "$0")" && pwd)"'
assert script.count(old)==1
script=script.replace(old,'here="$S1_A03_INTEGRATION"')
line='cp "$here/Cargo.lock.in" "$work/Cargo.lock"'
assert script.count(line)==1
script=script.replace(line,line+r'''
cmp "$here/Cargo.lock.in" "$work/Cargo.lock"
cp "$work/Cargo.lock" "$S1_A03_AUDIT/lock-before"
# A/B metadata in exact Cargo version, same scratch target and lock.
cp "$a03/crates/strata-terrain/src/shared.rs" "$work/src/lib.rs"
status=0
cargo +1.85.1 metadata --locked --format-version 1 --manifest-path "$work/Cargo.toml" > "$S1_A03_AUDIT/symlink-metadata.json" 2> "$S1_A03_AUDIT/symlink-metadata.log" || status=$?
printf '%s\n' "$status" > "$S1_A03_AUDIT/symlink-exit.txt"
test "$status" -ne 0
grep -F 'workspace.package.edition' "$S1_A03_AUDIT/symlink-metadata.log"
python3 "$S1_A03_WRAPPER" --rewrite "$work" "$S1_A03_AUDIT"
cmp "$here/Cargo.lock.in" "$work/Cargo.lock"
# lib target must exist before Cargo metadata.
cp "$a03/crates/strata-terrain/src/shared.rs" "$work/src/lib.rs"
cargo +1.85.1 metadata --locked --format-version 1 --manifest-path "$work/Cargo.toml" > "$S1_A03_AUDIT/resolved-metadata.json"
cmp "$here/Cargo.lock.in" "$work/Cargo.lock"
''')
# Preserve failure evidence, always check scratch lock even on failure.
oldtrap="trap 'rm -rf \"$work\"' EXIT"
assert script.count(oldtrap)==1
script=script.replace(oldtrap,r'''finish() {
    rc=$?
    if test -f "$work/Cargo.lock"; then
        cp "$work/Cargo.lock" "$S1_A03_AUDIT/lock-after"
        cmp "$here/Cargo.lock.in" "$work/Cargo.lock" || rc=1
    fi
    rm -rf "$work"
    exit "$rc"
}
trap finish EXIT''')
(audit/"execution.diff").write_text("".join(difflib.unified_diff(raw.decode().splitlines(keepends=True),script.splitlines(keepends=True),fromfile="reviewed/check.sh",tofile="scratch-check.sh")))
(audit/"execution.sh").write_text(script)
env=dict(os.environ,S1_A03_INTEGRATION=str(here),S1_A03_AUDIT=str(audit),S1_A03_WRAPPER=str(Path(__file__).resolve()))
assert not Path(env["CARGO_TARGET_DIR"]).exists()
rc=subprocess.run(["bash",str(audit/"execution.sh"),str(a01),str(manifest),str(generator),str(params),str(handoff),str(out)],env=env).returncode
assert original.read_bytes()==raw
assert (audit/"lock-before").read_bytes()==(audit/"lock-after").read_bytes()==(here/"Cargo.lock.in").read_bytes()
if (audit/"resolved-metadata.json").stat().st_size:
    meta=json.loads((audit/"resolved-metadata.json").read_text())
    lock=tomllib.loads((here/"Cargo.lock.in").read_text())["package"]
    packages=meta["packages"]
    assert {(p["name"],p["version"],p.get("source")) for p in packages}=={(p["name"],p["version"],p.get("source")) for p in lock}
    local={p["name"]:p for p in packages if p["source"] is None}
    expected={"strata-core":a01/"crates/strata-core/Cargo.toml","strata-math":a01/"crates/strata-math/Cargo.toml","strata-world":a01/"crates/strata-world/Cargo.toml","strata-a03-terrain":src/"experiments/agent-03/Cargo.toml"}
    for name,p in expected.items():
        assert Path(local[name]["manifest_path"])==p and local[name]["edition"]=="2021"
        assert all(Path(t["src_path"]).resolve()==Path(t["src_path"]) for t in local[name]["targets"])
    byid={p["id"]:p for p in packages}
    bykey={(p["name"],p["version"]):p for p in lock}
    for node in meta["resolve"]["nodes"]:
        p=byid[node["id"]]
        wanted={x.split()[0] for x in bykey[(p["name"],p["version"])].get("dependencies",[])}
        assert {byid[x]["name"] for x in node["dependencies"]}==wanted,(p["name"],wanted)
    (audit/"graph-verification.json").write_text(json.dumps({"packages":len(packages),"local":len(local),"locked_edges_match":True,"lock_sha256":hashlib.sha256((here/"Cargo.lock.in").read_bytes()).hexdigest(),"exit":rc},indent=2))
sys.exit(rc)
