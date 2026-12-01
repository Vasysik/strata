#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
a01="$(cd "${1:?path to A01 root checkout required}" && pwd)"
a03="$(cd "$here/.." && pwd)"
expected=0445e34ec7ee1d6a59dbf99d1f93dc04780723ba
test "$(git -C "$a01" rev-parse HEAD)" = "$expected"
test -z "$(git -C "$a01" status --porcelain --untracked-files=no)"
test -f "$a01/crates/strata-core/Cargo.toml"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir "$work/src"
ln -s "$a01" "$work/a01"
ln -s "$a03" "$work/a03"
cp "$here/Cargo.toml.in" "$work/Cargo.toml"
cp "$here/Cargo.lock.in" "$work/Cargo.lock"
cp "$here/lib.rs" "$work/src/lib.rs"
cargo +1.85.1 test --locked --manifest-path "$work/Cargo.toml"
cargo +1.85.1 clippy --locked --manifest-path "$work/Cargo.toml" --all-targets -- -D warnings
