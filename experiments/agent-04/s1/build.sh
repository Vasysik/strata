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
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
export S1_MANIFEST="$inputs/manifest.bin"
export S1_GENERATOR="$inputs/generator.txt"
export S1_PARAMS="$inputs/params.txt"
# Verify exact bytes of all committed generator inputs against the assembled
# tree, before calling any producer. No local manifest generation/fallback.
# The common A01 CLI is the only manifest builder/verifier.
cargo +1.85.1 run --locked --release --manifest-path "$src/Cargo.toml" --target-dir "$tmp/target" -p strata-world --bin s1_manifest -- verify "$src" "$list" "$inputs"
cmp "$here/main.rs" "$src/experiments/agent-04/s1/main.rs"
grep -Fxq 'experiments/agent-04/s1/main.rs' "$list"
grep -Fxq 'crates/strata-history/Cargo.toml' "$list"
grep -Fxq 'crates/strata-history/src/lib.rs' "$list"
grep -Fxq 'experiments/agent-03/integration/lib.rs' "$list"
grep -Fxq 'experiments/agent-03/src/lib.rs' "$list"
grep -Fxq 'experiments/agent-03/src/c1.rs' "$list"
rustup run 1.85.1 rustc -Vv
cargo +1.85.1 -V
target="$tmp/target"
cargo +1.85.1 build --locked --release --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-core -p strata-math -p strata-world -p strata-history
cargo +1.85.1 test --locked --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-history
cargo +1.85.1 build --locked --release --lib --manifest-path "$src/experiments/agent-03/Cargo.toml" --target-dir "$target"
args=(--edition=2021 -L "dependency=$target/release/deps" --extern "strata_core=$target/release/libstrata_core.rlib" --extern "strata_math=$target/release/libstrata_math.rlib" --extern "strata_world=$target/release/libstrata_world.rlib" --extern "strata_a03_terrain=$target/release/libstrata_a03_terrain.rlib")
rustup run 1.85.1 rustc "${args[@]}" -C opt-level=3 --crate-name strata_a03_c1 --crate-type rlib "$src/experiments/agent-03/integration/lib.rs" -o "$tmp/libstrata_a03_c1.rlib"
args+=(-L "dependency=$tmp" --extern "strata_a03_c1=$tmp/libstrata_a03_c1.rlib" --extern "strata_history=$target/release/libstrata_history.rlib")
rustup run 1.85.1 rustc "${args[@]}" -C opt-level=3 --test "$here/main.rs" -o "$tmp/tests"
"$tmp/tests"
rustup run 1.85.1 rustc "${args[@]}" -C opt-level=3 -D warnings "$here/main.rs" -o "$tmp/history"
# Stage outputs privately; do not expose partial or invalid data as Pages.
mkdir "$tmp/first" "$tmp/second"
if [[ -n "$(ls -A "$out")" ]]; then
    echo "refusing to overwrite an existing S1 artifact" >&2
    exit 2
fi
for run in first second; do
    "$tmp/history" "$S1_MANIFEST" "$S1_GENERATOR" "$S1_PARAMS" "$tmp/$run" > "$tmp/$run/history.json"
    python3 "$here/verify.py" "$tmp/$run/history.json"
done
diff -r "$tmp/first" "$tmp/second"
cmp "$S1_MANIFEST" "$tmp/first/manifest.bin"
cp "$S1_GENERATOR" "$S1_PARAMS" "$inputs/world-id.txt" "$inputs/build.json" "$inputs/SHA256SUMS" "$tmp/first/"
python3 - "$here/atlas.template.html" "$tmp/first/history.json" "$tmp/first/index.html" <<'PY'
import json
import sys
from pathlib import Path
template, graph, out = map(Path, sys.argv[1:])
data = json.dumps(json.loads(graph.read_text()), separators=(",", ":"), ensure_ascii=True)
out.write_text(template.read_text().replace("__GRAPH__", data.replace("<", "\\u003c")), encoding="utf-8")
PY
# Strict checks are mandatory. Evidence of failures belongs in A11's CI log.
cargo +1.85.1 fmt --manifest-path "$src/Cargo.toml" --package strata-history -- --check
cargo +1.85.1 clippy --locked --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-history --all-targets -- -D warnings
rustup run 1.85.1 rustfmt --edition 2021 --check "$here/main.rs"
rustup run 1.85.1 clippy-driver "${args[@]}" --test -D warnings "$here/main.rs" -o "$tmp/clippy-test"
cp -a "$tmp/first/." "$out/"
printf 'Validated S1 artifact: %s\n' "$out"
