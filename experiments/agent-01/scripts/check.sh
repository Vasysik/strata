#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
python3 scripts/oracle.py > "$out/oracle.txt"
cmp fixtures/vectors.txt "$out/oracle.txt"
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
cargo run --locked --quiet --bin vectors > "$out/native.txt"
cmp fixtures/vectors.txt "$out/native.txt"
cargo build --locked --release --target wasm32-unknown-unknown -p strata-a01-wasm
node scripts/wasm-parity.mjs target/wasm32-unknown-unknown/release/strata_a01_wasm.wasm "$out/native.txt" fixtures/vectors.txt
sha256sum fixtures/vectors.txt "$out/native.txt"
