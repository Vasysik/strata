#!/usr/bin/env bash
# Usage: bash run-a05-route.sh /absolute/path/to/experiments/agent-05 > route.csv
set -euo pipefail
a05="$(realpath "$1")"
here="$(cd "$(dirname "$0")" && pwd)"
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
mkdir -p "$temp/src"
cp "$here/integration/a05_route.rs" "$temp/src/main.rs"
# A05/A07 keep independent workspaces. This scratch harness has no network
# dependencies and never changes the producer checkout or the root workspace.
python3 - "$temp" "$a05" "$here" <<'PY'
import json, pathlib, sys
temp, a05, a07 = sys.argv[1:]
pathlib.Path(temp, "Cargo.toml").write_text(
    '[package]\nname = "a07-a05-route"\nversion = "0.1.0"\nedition = "2021"\n'
    '[workspace]\n[dependencies]\n'
    'strata-a05-panel = { path = ' + json.dumps(a05) + ' }\n'
    'strata-a07-controller = { path = ' + json.dumps(a07) + ' }\n'
)
PY
cargo run --offline --manifest-path "$temp/Cargo.toml"
