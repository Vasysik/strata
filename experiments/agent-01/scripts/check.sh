#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
fixture=experiments/agent-01/fixtures/vectors.txt
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
python3 experiments/agent-01/scripts/oracle.py > "$out/oracle.txt"
cmp "$fixture" "$out/oracle.txt"
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
cargo build --locked --workspace
cargo run --locked --quiet -p strata-world --bin vectors > "$out/native.txt"
cmp "$fixture" "$out/native.txt"
cargo build --locked --release --target wasm32-unknown-unknown -p strata-web
node experiments/agent-01/scripts/wasm-parity.mjs target/wasm32-unknown-unknown/release/strata_web.wasm "$out/native.txt" "$fixture"
sha256sum "$fixture" "$out/native.txt"
