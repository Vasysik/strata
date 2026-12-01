#!/bin/sh
set -eu
cd "$(dirname "$0")/core"
rustup target add wasm32-unknown-unknown
cargo test
cargo build --release --target wasm32-unknown-unknown
cp target/wasm32-unknown-unknown/release/strata_core.wasm strata_core.wasm
