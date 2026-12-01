#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
a01="$(cd "${1:?path to A01 root checkout required}" && pwd)"
a03="$(cd "$here/.." && pwd)"
expected=b5281829c2a6494a02b4aa5acb66aec298115750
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
# Optional real S1 export. No fixture substitution if inputs are absent.
if [ "$#" -ne 1 ]; then
    test "$#" -eq 6 || { echo "usage: check.sh A01_ROOT MANIFEST GENERATOR PARAMS A04_HANDOFF_JSON OUTPUT" >&2; exit 2; }
    cp "$here/export.rs" "$work/src/main.rs"
    cp "$here/engineering.html" "$work/src/engineering.html"
    python3 "$here/handoff.py" prepare "$2" "$5" "$work/grade.csv"
    cargo +1.85.1 clippy --locked --manifest-path "$work/Cargo.toml" --all-targets -- -D warnings
    mkdir -p "$6"
    cargo +1.85.1 run --locked --release --manifest-path "$work/Cargo.toml" -- "$2" "$3" "$4" "$work/grade.csv" "$6"
    python3 "$here/handoff.py" verify "$2" "$5" "$6"
fi
