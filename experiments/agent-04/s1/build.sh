#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(git -C "$here" rev-parse --show-toplevel)"
out="$(mkdir -p "${1:-$here/dist}" && cd "${1:-$here/dist}" && pwd)"
a01=454139482bb88f7c4cc1cd3904351b191cbd9ea2
a03=b52469cf8f9b8319a07727371f3ce95c3a3ce28e
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
for agent in a01 a03; do
    sha="${!agent}"
    if ! git -C "$repo" cat-file -e "$sha^{commit}"; then
        git -C "$repo" fetch --no-tags origin "$sha"
    fi
    mkdir "$tmp/$agent"
    git -C "$repo" archive "$sha" "experiments/agent-${agent#a}" | tar -xf - -C "$tmp/$agent"
    cargo build --locked --lib --manifest-path "$tmp/$agent/experiments/agent-${agent#a}/Cargo.toml" --target-dir "$tmp/target"
done
rustc -Vv
cargo -V
args=(--edition=2021 -L "dependency=$tmp/target/debug/deps" --extern "strata_a01_core=$tmp/target/debug/libstrata_a01_core.rlib" --extern "strata_a03_terrain=$tmp/target/debug/libstrata_a03_terrain.rlib")
# Do not hide lint failures: run rustfmt and clippy-driver as distinct checks in A11.
rustc "${args[@]}" --test "$here/main.rs" -o "$tmp/tests"
"$tmp/tests"
rustc "${args[@]}" -D warnings "$here/main.rs" -o "$tmp/history"
"$tmp/history" "${2:-42}" > "$out/history.json"
python3 "$here/verify.py" "$out/history.json"
python3 - "$here/atlas.template.html" "$out/history.json" "$out/index.html" <<'PY'
import json
import sys
from pathlib import Path
template, graph, out = map(Path, sys.argv[1:])
data = json.dumps(json.loads(graph.read_text()), separators=(",", ":"), ensure_ascii=True)
out.write_text(template.read_text().replace("__GRAPH__", data.replace("<", "\\u003c")), encoding="utf-8")
PY
printf 'Static atlas and source graph: %s\n' "$out"
