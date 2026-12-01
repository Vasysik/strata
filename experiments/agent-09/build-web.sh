#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out="$(realpath -m "${1:-target/a09-web}")"
mkdir -p "$out"
cargo build --locked --release --target wasm32-unknown-unknown --lib
cp target/wasm32-unknown-unknown/release/strata_a09_signed_log.wasm "$out/"
cp web/index.html web/outbox.mjs "$out/"
cargo run --locked --quiet --bin a09-manifest -- "$out/manifest.bin"
