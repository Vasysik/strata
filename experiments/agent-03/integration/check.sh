#!/usr/bin/env bash
set -euo pipefail
# Run with the path to A01's checked-out experiments/agent-01 directory.
# A11 must verify the pinned snapshot before execution.
here="$(cd "$(dirname "$0")" && pwd)"
a01="$(cd "${1:?path to A01 experiment required}" && pwd)"
a03="$(cd "$here/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir "$work/src"
ln -s "$a01" "$work/a01"
ln -s "$a03" "$work/a03"
cp "$here/Cargo.toml.in" "$work/Cargo.toml"
cp "$here/Cargo.lock.in" "$work/Cargo.lock"
cp "$here/lib.rs" "$work/src/lib.rs"
cargo test --locked --manifest-path "$work/Cargo.toml"
