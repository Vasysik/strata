#!/usr/bin/env bash
# Explicit commands for reviewed snapshot fixtures. No README/script discovery.
set -uo pipefail
id="$1"
source_root="$(realpath "$2")"
out="$(realpath -m "$3")"
qa="$(realpath "$(dirname "$0")")"
mkdir -p "$out"
cd "$source_root/experiments/agent-$id" || exit 1
if [[ "$id" == 01 && -f "$source_root/Cargo.toml" ]]; then cd "$source_root" || exit 1; fi
export CARGO_TERM_COLOR=never
fail=0
printf 'check\texit\n' > "$out/status.tsv"
run() {
  local name="$1"; shift
  echo "=== $name: $* ==="
  "$@" > "$out/$name.log" 2>&1
  local code=$?
  cat "$out/$name.log"
  printf '%s\t%s\n' "$name" "$code" >> "$out/status.tsv"
  if ((code)); then fail=1; fi
  return "$code"
}
capture() {
  local name="$1" file="$2"; shift 2
  run "$name" bash -c 'dest="$1"; shift; "$@" > "$dest"' _ "$file" "$@"
}
run host bash -c 'uname -a; lscpu; python --version; node --version; rustc -Vv; cargo -V'
if [[ -f Cargo.toml ]]; then
  if [[ ! -f Cargo.lock ]]; then
    run committed-lock false
    run resolve cargo generate-lockfile
  fi
  if [[ -f Cargo.lock ]]; then cp Cargo.lock "$out/Cargo.lock"; fi
  run fmt cargo fmt --all -- --check
  run native-tests cargo test --locked --workspace
  run native-build cargo build --locked --workspace
  run clippy cargo clippy --locked --workspace --all-targets -- -D warnings
fi
case "$id" in
  00) echo 'Archived C0 only; NOT C1 acceptance' > "$out/scope.txt"
      run oracle python3 conformance.py -v ;;
  01)
    fixture=experiments/agent-01/fixtures/vectors.txt
    scripts=experiments/agent-01/scripts
    run legacy-fmt cargo fmt --manifest-path prototype/core/Cargo.toml -- --check
    run oracle-syntax python3 -m py_compile "$scripts/oracle.py"
    capture oracle "$out/oracle.txt" python3 "$scripts/oracle.py"
    run oracle-golden cmp "$fixture" "$out/oracle.txt"
    capture native-vectors "$out/native.txt" cargo run --locked --quiet -p strata-world --bin vectors
    run native-golden cmp "$fixture" "$out/native.txt"
    run c1-fixture sha256sum "$fixture" "$out/native.txt"
    run c1-4228 python3 -c 'import hashlib,pathlib,sys; b=pathlib.Path(sys.argv[1]).read_bytes(); assert len(b)==4228 and hashlib.sha256(b).hexdigest()=="8d260789ccdb2a7bf53325ca827d2ab3062e2a7e2afed4d11c0dff37bbe97b1f"' "$fixture"
    run wasm-target rustup target add wasm32-unknown-unknown
    run wasm-build cargo build --locked --release --target wasm32-unknown-unknown -p strata-web
    run wasm-parity node "$scripts/wasm-parity.mjs" target/wasm32-unknown-unknown/release/strata_web.wasm "$out/native.txt" "$fixture"
    run pages-package bash crates/strata-web/build-pages.sh "$out/c1"
    if [[ "$(uname -m)" == x86_64 ]]; then
      run c1-browser python3 "$qa/c1_browser.py" "$out/c1" "$out"
    fi
    if [[ ! -s "$out/native.txt" ]]; then
      # Keep failures red. Diagnostic resolution occurs only after locked checks.
      run diagnostic-lock cargo generate-lockfile
      if [[ -f Cargo.lock ]]; then cp Cargo.lock "$out/diagnostic-Cargo.lock"; fi
    fi ;;
  02)
    run js node --check renderer.js
    run wasm-target rustup target add wasm32-unknown-unknown
    run wasm-build cargo build --locked --release --target wasm32-unknown-unknown
    python3 -m http.server 8082 --bind 127.0.0.1 > "$out/http.log" 2>&1 &
    server=$!
    trap 'kill "$server" 2>/dev/null || true' EXIT
    run http-ready bash -c 'for i in {1..30}; do curl -fsS http://127.0.0.1:8082/ >/dev/null && exit 0; sleep 1; done; exit 1'
    run browser python3 smoke.py
    if [[ -d artifacts ]]; then cp -r artifacts "$out/renderer"; fi
    run pages-package python3 package_pages.py "$out/preview-prefix/experiments/a02"
    python3 -m http.server 8083 --bind 127.0.0.1 --directory "$out/preview-prefix" > "$out/pages-http.log" 2>&1 &
    pkg_server=$!
    trap 'kill "$server" "$pkg_server" 2>/dev/null || true' EXIT
    run pages-http bash -c 'for i in {1..20}; do curl -fsS http://127.0.0.1:8083/experiments/a02/ >/dev/null && exit 0; sleep 1; done; exit 1'
    run packaged-browser python3 smoke.py --url 'http://127.0.0.1:8083/experiments/a02/?packaged=1'
    if [[ -d artifacts ]]; then cp -r artifacts "$out/renderer-packaged"; fi ;;
  03)
    run wasm-target rustup target add wasm32-unknown-unknown
    run wasm-build cargo build --locked --lib --target wasm32-unknown-unknown
    run release cargo build --locked --release
    run terrain /usr/bin/time -v target/release/strata-a03-terrain 42 -1 0 "$out/atlas"
    run terrain-repeat target/release/strata-a03-terrain 42 -1 0 "$RUNNER_TEMP/a03-repeat"
    run repeat bash -c 'set -e; n=0; for f in "$1"/*.csv "$1"/*.ppm; do [[ -f "$f" ]] || continue; cmp "$f" "$2/$(basename "$f")"; n=$((n+1)); done; test "$n" -gt 0' _ "$out/atlas" "$RUNNER_TEMP/a03-repeat" ;;
  04)
    capture graph "$out/graph.json" cargo run --locked -- json
    run json python3 -m json.tool "$out/graph.json"
    capture atlas "$out/atlas.html" cargo run --locked -- atlas
    run atlas-browser python3 "$qa/experiment_browser.py" preview "$out/atlas.html" "$out" ;;
  05)
    run wasm-target rustup target add wasm32-unknown-unknown
    run wasm-build cargo build --locked --lib --target wasm32-unknown-unknown
    run export cargo run --locked -- "$out/buildings"
    run geometry python3 "$qa/experiment_browser.py" geometry "$out/buildings" "$out" ;;
  06)
    run materials-js node integration/materials-test.mjs
    run gallery-tests python3 -m unittest -v test_c1_gallery.py
    run atlas cargo run --locked --release -- "$out/atlas" 42
    run repeat cargo run --locked --release -- "$RUNNER_TEMP/a06-repeat" 42
    run albedo cmp "$out/atlas/albedo.rgba" "$RUNNER_TEMP/a06-repeat/albedo.rgba"
    run roughness cmp "$out/atlas/roughness.r8" "$RUNNER_TEMP/a06-repeat/roughness.r8"
    run hashes sha256sum "$out/atlas/albedo.rgba" "$out/atlas/roughness.r8"
    run wasm-target rustup target add wasm32-unknown-unknown
    run wasm-build cargo build --locked --lib --target wasm32-unknown-unknown
    run atlas-browser python3 "$qa/experiment_browser.py" preview "$out/atlas/preview.html" "$out" ;;
  07) run scene-js node --check web/scene.mjs
      run wasm-target rustup target add wasm32-unknown-unknown
      run wasm-build cargo build --locked --lib --target wasm32-unknown-unknown
      capture trace "$out/trace.csv" cargo run --locked -- --trace
      run physics-release cargo build --locked --release --lib --target wasm32-unknown-unknown
      mkdir -p "$out/physics-site"
      run physics-package bash -c 'cp web/* "$1/"; cp target/wasm32-unknown-unknown/release/strata_a07_controller.wasm "$1/"' _ "$out/physics-site"
      python3 -m http.server 8087 --bind 127.0.0.1 --directory "$out/physics-site" > "$out/physics-http.log" 2>&1 &
      server=$!; trap 'kill "$server" 2>/dev/null || true' EXIT
      run physics-http bash -c 'for i in {1..20}; do curl -fsS http://127.0.0.1:8087/ >/dev/null && exit 0; sleep 1; done; exit 1'
      run physics-browser python3 web/smoke.py http://127.0.0.1:8087/ "$out/physics.png"
      run scene-smoke node web/scene-smoke.mjs "$out/physics-site/strata_a07_controller.wasm"
      run trace-check python3 -c 'import csv,sys; rows=list(csv.reader(open(sys.argv[1]))); assert len(rows)>2 and len(rows[0])>1' "$out/trace.csv" ;;
  08) run js node --check web/client.js
      run e1-codec node e1-test.cjs
      run network-smoke python3 smoke.py ;;
  09) run partitions cargo test --locked permutations_and_partition
      run recovery cargo test --locked restart_and_corruption
      run wasm-web bash build-web.sh "$out/web"
      run browser-chromium python3 web/smoke.py "$out/web" "$out/browser-chromium" chromium
      run browser-firefox python3 web/smoke.py "$out/web" "$out/browser-firefox" firefox
      if grep -q "lock file.*needs to be updated" "$out/native-tests.log"; then
        run diagnostic-lock cargo generate-lockfile
        if [[ -f Cargo.lock ]]; then cp Cargo.lock "$out/diagnostic-Cargo.lock"; fi
      fi ;;
  10) run s1-model node s1-test.mjs
      run s1-input node s1-input-test.mjs
      run s1-tracker node s1-route-tracker-test.mjs
      run s1-runtime node --check runtime.mjs
      run s1-app node --check s1-app.mjs
      run s1-stage node --check stage-s1.mjs
      run js-app node --check app.mjs
      run js-stage node --check stage-3d.mjs
      run js-preview node preview-test.mjs
      run js-3d node --check preview.mjs
      run legacy-wasm bash "$source_root/prototype/build-wasm.sh"
      run legacy-stage node stage-3d.mjs "$out/legacy-site"
      run legacy-chromium python3 preview-smoke.py "$out/legacy-site" "$out/legacy-chromium" --browser chromium
      run legacy-firefox python3 preview-smoke.py "$out/legacy-site" "$out/legacy-firefox" --browser firefox
      run js-audio node --check audio.mjs
      run js-tests node test.mjs
      run chromium python3 "$qa/experiment_browser.py" a10 "$PWD" "$out" chromium
      run firefox python3 "$qa/experiment_browser.py" a10 "$PWD" "$out" firefox ;;
  *) exit 2 ;;
esac
exit "$fail"
