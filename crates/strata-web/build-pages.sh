#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root"
out="${1:-target/pages/c1}"
mkdir -p "$out"
cargo build --locked --release --target wasm32-unknown-unknown -p strata-web
cargo run --locked --quiet -p strata-world --bin vectors > "$out/native-vectors.txt"
cp target/wasm32-unknown-unknown/release/strata_web.wasm "$out/strata_web.wasm"
cp experiments/agent-01/fixtures/vectors.txt "$out/vectors.txt"
cp crates/strata-web/www/index.html crates/strata-web/www/c1.mjs "$out/"
node experiments/agent-01/scripts/wasm-parity.mjs "$out/strata_web.wasm" "$out/native-vectors.txt" "$out/vectors.txt"
(cd "$out" && sha256sum strata_web.wasm vectors.txt native-vectors.txt c1.mjs index.html > SHA256SUMS)
