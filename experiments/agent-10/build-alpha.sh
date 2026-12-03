#!/usr/bin/env bash
# Build the alpha from existing official outputs, never generate a manifest/history/terrain/building.
set -euo pipefail
src="$1"; actual="$2"; physics="$3"; storage="$4"; legacy="$5"; evidence="$6"
here="$(cd "$(dirname "$0")" && pwd)"
a06="$src/experiments/agent-06"; a02="$src/experiments/agent-02"
gen="$actual/genesis"; hist="$actual/history"; b="$actual/building"
work="$evidence/work"; mkdir -p "$work"
if [ "$#" -eq 8 ]; then
  # The A02 package already staged successfully; its first review browser failed,
  # so this is a byte-verified input, NOT a GPU acceptance result.
  cp -a "$7" "$evidence/renderer"
  cp -a "$8" "$evidence/materials"
  python "$here/alpha-producer-check.py" "$evidence/renderer" "$evidence/materials"
else
bash "$a06/integration/build-seed.sh" "$src" "$work/material-bridge"
tiles=("$b"/terrain-*.tile.c1)
test "${#tiles[@]}" -eq 4
python "$a06/integration/build_package.py" "$hist/history.json" "$hist/handoff.json" "$b/building.c1" "$hist/selected-terrain-query.bin" "$hist/selected-parcel.bin" "$hist/history-0-0.bin" "$gen/manifest.bin" "$gen/generator.txt" "$gen/params.txt" "$work/material-bridge/visual-seed" "$evidence/materials" --exposure 850 --route-dir "$b" --tiles "${tiles[@]}"
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$a02/Cargo.toml" --target-dir "$work/a02-target"
python "$a02/stage_s1.py" "$gen/manifest.bin" "$gen/generator.txt" "$gen/params.txt" "$hist/handoff.json" "$actual/terrain" "$b" "$evidence/materials" "$evidence/renderer" --wasm "$work/a02-target/wasm32-unknown-unknown/release/strata_a02.wasm"
fi
target="$work/project-target"
cargo +1.85.1 build --locked --manifest-path "$src/Cargo.toml" -p strata-core -p strata-world -p strata-math --target-dir "$target"
rustc +1.85.1 --edition=2021 -D warnings -L "dependency=$target/debug/deps" --extern "strata_core=$target/debug/libstrata_core.rlib" --extern "strata_math=$target/debug/libstrata_math.rlib" --extern "strata_world=$target/debug/libstrata_world.rlib" "$here/s1-project.rs" -o "$work/s1-project"
python - "$actual/pins.json" "$work/producers.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]))
a={"A"+k:v["sha"] for k,v in p["agents"].items() if "01"<=k<="07"}
a["A07"]="4ac9fbedb9dda0d44d030525a0b390267f3db0e2"
json.dump(a,open(sys.argv[2],"w"),indent=2)
PY
python "$here/prepare-s1.py" "$gen/manifest.bin" "$gen/generator.txt" "$gen/params.txt" "$evidence/renderer" "$b" "$hist/selected-parcel.bin" "$hist/history-0-0.bin" "$hist/history.json" "$hist/handoff.json" "$evidence/materials" "$work/s1-project" "$physics/physics-site/scene.mjs" "$physics/physics-site/strata_a07_controller.wasm" "$work/producers.json" "$work/producer" --history-extra "$hist/history--1-0.bin"
node "$here/stage-s1.mjs" "$work/producer" "$evidence/site" "$legacy" "$storage"
# Keep only output evidence, not compiler target caches.
rm -rf "$work"
