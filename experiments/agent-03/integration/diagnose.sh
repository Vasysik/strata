#!/usr/bin/env bash
# Read-only diagnostic and natural artifact, independent of successful history.
set -euo pipefail
if [[ $# != 4 ]]; then
    echo "usage: diagnose.sh ASSEMBLED_ROOT REVIEWED_SOURCE_LIST MANIFEST_PACKAGE OUTPUT_DIR" >&2
    exit 2
fi
root="$(cd "$1" && pwd)"
list="$(realpath "$2")"
package="$(cd "$3" && pwd)"
out="$(realpath -m "$4")"
here="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$out"
# Execute only from the actual reviewed tree. No old QA manifest fallback.
cargo +1.85.1 run --locked --release --manifest-path "$root/Cargo.toml" -p strata-world --bin s1_manifest -- verify "$root" "$list" "$package"
cargo +1.85.1 run --locked --release --manifest-path "$root/Cargo.toml" -p strata-terrain --example s1_nature -- "$package/manifest.bin" "$package/generator.txt" "$package/params.txt" "$out"
python3 "$here/diagnose.py" "$out"
