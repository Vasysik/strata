#!/usr/bin/env bash
# Build against the supplied, reviewed A01 checkout, never another canonical core.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
a01="$(realpath "$1")"
out="$(realpath -m "$2")"
mkdir -p "$out"
git -C "$a01" rev-parse HEAD > "$out/a01-sha.txt"
target="$out/target"
cargo +1.85.1 build --locked --manifest-path "$a01/Cargo.toml" -p strata-core --target-dir "$target"
args=(--edition=2021 -L "dependency=$target/debug/deps" --extern "strata_core=$target/debug/libstrata_core.rlib")
rustc +1.85.1 "${args[@]}" --test "$here/visual_seed.rs" -o "$out/seed-tests"
"$out/seed-tests"
rustc +1.85.1 "${args[@]}" -D warnings "$here/visual_seed.rs" -o "$out/visual-seed"
