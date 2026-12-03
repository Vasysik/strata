#!/usr/bin/env bash
# A00/A11 assemble immutable source snapshots; A01 supplies the exact manifest.
set -euo pipefail
if [[ $# != 4 ]]; then
    echo "usage: build.sh OUTPUT_DIR MANIFEST_DIR ASSEMBLED_SOURCE_ROOT REVIEWED_SOURCE_LIST" >&2
    exit 2
fi
here="$(cd "$(dirname "$0")" && pwd)"
out="$(mkdir -p "$1" && cd "$1" && pwd)"
inputs="$(cd "$2" && pwd)"
src="$(cd "$3" && pwd)"
list="$(realpath "$4")"
if [[ -n "$(ls -A "$out")" ]]; then
    echo "refusing to overwrite an existing S1 artifact" >&2
    exit 2
fi
mkdir "$out/diagnostics"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
export S1_MANIFEST="$inputs/manifest.bin"
export S1_GENERATOR="$inputs/generator.txt"
export S1_PARAMS="$inputs/params.txt"
target="$tmp/target"
# Only A01's canonical file names; old long names identify source documents,
# not the artifact. Never reconstruct or alias a missing package.
for path in manifest.bin generator.txt params.txt world-id.txt SHA256SUMS build.json; do
    test -f "$inputs/$path"
done
for path in main.rs verify.py report_selection.py atlas.template.html browser_smoke.py build.sh; do
    cmp "$here/$path" "$src/experiments/agent-04/s1/$path"
done
for path in crates/strata-history/Cargo.toml crates/strata-history/src/lib.rs experiments/agent-04/s1/main.rs crates/strata-terrain/Cargo.toml crates/strata-terrain/src/lib.rs crates/strata-terrain/src/nature.rs crates/strata-terrain/src/c1.rs crates/strata-terrain/src/shared.rs; do
    grep -Fxq "$path" "$list"
done
rustup run 1.85.1 rustc -Vv
cargo +1.85.1 -V
# Compile the actual producer crates before the manifest gate, but never
# execute S1 on an unreviewed manifest or substitute old fixture data.
cargo +1.85.1 build --locked --release --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-core -p strata-math -p strata-world -p strata-history -p strata-terrain 2>&1 | tee "$out/diagnostics/root-build.log"
args=(--edition=2021 -L "dependency=$target/release/deps" --extern "strata_core=$target/release/libstrata_core.rlib" --extern "strata_math=$target/release/libstrata_math.rlib" --extern "strata_world=$target/release/libstrata_world.rlib" --extern "strata_terrain=$target/release/libstrata_terrain.rlib" --extern "strata_history=$target/release/libstrata_history.rlib")
rustup run 1.85.1 rustc "${args[@]}" -C opt-level=3 -D warnings "$here/main.rs" -o "$tmp/history" 2>&1 | tee "$out/diagnostics/history-build.log"
rustup run 1.85.1 rustc "${args[@]}" -C opt-level=3 --test "$here/main.rs" -o "$tmp/tests"
cargo +1.85.1 run --locked --release --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-world --bin s1_manifest -- verify "$src" "$list" "$inputs" 2>&1 | tee "$out/diagnostics/manifest.log"
# A03's actual producer exports the same fixed-pair cells, records and seam.
cargo +1.85.1 run --locked --release --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-terrain --example s1_nature -- "$S1_MANIFEST" "$S1_GENERATOR" "$S1_PARAMS" "$out/diagnostics/nature"
python3 "$src/experiments/agent-03/integration/diagnose.py" "$out/diagnostics/nature"
mkdir "$tmp/first" "$tmp/second"
for run in first second; do
    status=0
    "$tmp/history" "$S1_MANIFEST" "$S1_GENERATOR" "$S1_PARAMS" "$tmp/$run" > "$tmp/$run/history.json" 2> "$out/diagnostics/$run.log" || status=$?
    python3 "$here/report_selection.py" "$out/diagnostics/nature" "$out/diagnostics/$run.log" "$out/diagnostics/$run.json"
    if [[ "$status" != 0 ]]; then
        tail -n 40 "$out/diagnostics/$run.log" >&2
        exit "$status"
    fi
    python3 "$here/verify.py" "$tmp/$run/history.json"
done
cmp "$out/diagnostics/first.log" "$out/diagnostics/second.log"
cmp "$out/diagnostics/first.json" "$out/diagnostics/second.json"
diff -r "$tmp/first" "$tmp/second"
cmp "$S1_MANIFEST" "$tmp/first/manifest.bin"
"$tmp/tests" --nocapture > "$out/diagnostics/tests.log" 2>&1 || {
    tail -n 40 "$out/diagnostics/tests.log" >&2
    exit 1
}
cargo +1.85.1 test --locked --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-history -p strata-terrain 2>&1 | tee "$out/diagnostics/root-tests.log"
cp "$S1_GENERATOR" "$S1_PARAMS" "$inputs/world-id.txt" "$inputs/build.json" "$inputs/SHA256SUMS" "$tmp/first/"
python3 - "$here/atlas.template.html" "$tmp/first/history.json" "$tmp/first/index.html" <<'PY'
import json
import sys
from pathlib import Path
template, graph, out = map(Path, sys.argv[1:])
data = json.dumps(json.loads(graph.read_text()), separators=(",", ":"), ensure_ascii=True)
out.write_text(template.read_text().replace("__GRAPH__", data.replace("<", "\\u003c")), encoding="utf-8")
PY
# Strict checks are mandatory. Evidence of failures stays in diagnostics.
cargo +1.85.1 fmt --manifest-path "$src/Cargo.toml" --package strata-history -- --check 2>&1 | tee "$out/diagnostics/history-fmt.log"
cargo +1.85.1 clippy --locked --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-history --all-targets -- -D warnings 2>&1 | tee "$out/diagnostics/history-clippy.log"
rustup run 1.85.1 rustfmt --edition 2021 --check "$here/main.rs" 2>&1 | tee "$out/diagnostics/adapter-fmt.log"
rustup run 1.85.1 clippy-driver "${args[@]}" --test -D warnings "$here/main.rs" -o "$tmp/clippy-test" 2>&1 | tee "$out/diagnostics/adapter-clippy.log"
python3 "$here/browser_smoke.py" "$tmp/first"
# Only the accepted static/record package is staged, diagnostics kept separate.
cp -a "$tmp/first/." "$out/"
printf 'Validated S1 artifact: %s\n' "$out"
