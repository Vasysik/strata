#!/usr/bin/env bash
# Use exact assembled A01/A03 sources (A11 verified manifest source closure).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
src="$(realpath "$1")"
out="$(realpath -m "$2")"
mkdir -p "$out"
target="$out/target"
cargo +1.85.1 build --locked --release --manifest-path "$src/Cargo.toml" --target-dir "$target" -p strata-core -p strata-math -p strata-world
cargo +1.85.1 build --locked --release --manifest-path "$src/experiments/agent-03/Cargo.toml" --target-dir "$target" --lib
args=(--edition=2021 -L "dependency=$target/release/deps" --extern "strata_core=$target/release/libstrata_core.rlib" --extern "strata_math=$target/release/libstrata_math.rlib" --extern "strata_world=$target/release/libstrata_world.rlib" --extern "strata_a03_terrain=$target/release/libstrata_a03_terrain.rlib")
rustc +1.85.1 "${args[@]}" -C opt-level=3 --crate-name strata_a03_c1 --crate-type rlib "$src/experiments/agent-03/integration/lib.rs" -o "$out/libstrata_a03_c1.rlib"
rustc +1.85.1 "${args[@]}" -L "dependency=$out" --extern "strata_a03_c1=$out/libstrata_a03_c1.rlib" -C opt-level=3 -D warnings "$here/selected_query.rs" -o "$out/selected-query"
