# A07 — local character controller experiment

Backlog P1-13 / P1-14 partial implementation; P1-15 focus-loss contract only; P8-05 / P8-09 local precursor. Issue #11. Not a production physics crate or canonical simulation.

## Reproduce

From repository root (Rust stable with Cargo, no external dependencies):
```sh
cargo test --manifest-path experiments/agent-07/Cargo.toml --locked
cargo run --manifest-path experiments/agent-07/Cargo.toml --locked -- --trace > /tmp/a07-trace.csv
cargo run --manifest-path experiments/agent-07/Cargo.toml --locked
```
Interactive terminal traversal: enter w/s (X), a/d (Z), c (crouch), f (sprint), l/j (climb/descend); combine letters (wc). Each line advances 15 ticks. b loses focus without moving, r recovers, q exits. CSV output reports real simulation positions, not prerecorded coordinates. Trace route starts at X=-6, crosses doorway near -3, stairs at 0..1.8, ramp at 3.5..5.5, then reaches low ceiling at 6.5..8. Fixture includes a ladder zone and separate landing. No browser/rendering claim.

## Iteration 1 mechanics
- Y up, feet position in local meters, 60 Hz. 0.6 m wide axis-aligned box, 1.75 m standing / 1.10 m crouch. Box is exact for axis-aligned boxes, conservative expansion of convex ramp halfspaces (can block corners early); simpler than capsule, no rotation.
- Continuous segment clipping against expanded static convex halfspaces; six-contact cap discards remainder. 0.1 mm skin. Gravity 9.81 m/s², terminal 30 m/s, normalized input at 3.5 / 6 / 2 m/s. 0.32 m step-up requires clear overhead, improved progress and walkable landing. Slopes <=45 degrees, 0.12 m ground snap. Explicit ladder volume and signed climb axis. Stand only with clearance. Bounded recovery around last safe pose then anchor; failure is explicit.
- Fixed-step integer time accumulator, at most 250 ms per advance; discard time on focus loss. Input adapter must clear held buttons and stop pointer input on blur / pointer lock loss. No catch-up after background pause.
- Local client simulation uses f64; same-process frame partition test does NOT prove native/WASM determinism. Camera interpolation and remote snapshots must not affect canonical events.

## Iteration 1 fixture / integration boundaries
All colliders and ladder volumes are hand-authored semantic fixtures in World::fixture, not generated terrain or A05 geometry. A02: feet position and eye height, Y-up, rebased local meters, fixed-step tick separate from visual interpolation; proposal only. A05: use canonical centimeter geometry with shared openings and collider shapes, convert to local meters after checked origin subtraction; stable collider ordering. A08: propose local feet pose + tick + stance; validate bounds/rates remotely, no authority or wire schema here. A10: owns touch/remap and interaction affordances; clear latched input on blur and pointer lock loss. A00 approves contracts before crate migration.

## Iteration 1 limitations and validation status (historical)
No spatial index (linear scan), dynamic rigid bodies, moving doors, capsule, arbitrary meshes, browser or touch harness, input remap or camera smoothing. Ladder requires explicit climb input; no automatic mantle; cliff snap and complex contact manifolds need further testing. Fixture trace is a native interactive diagnostic, not final visual acceptance. No assets/dependencies. All files original; repository license is owner decision.
Local environment lacks Rust/Cargo and direct Git DNS. Tests and trace are written but not executed at authoring time; CI A11 requested. Do not mark backlog complete. Next: run native tests/trace, fix failures, add shared-geometry adapter and WASM/browser input harness after A00 agreement. Rollback: discard this isolated branch; no changes to prototype or main.

## Iteration 2: C1 and integration
The original A11 run 46730327371 verified 9/9 native tests, build, WASM library and trace; fmt/clippy failed. The exact CI rustfmt diff and three diagnostics were applied. New code requires fresh strict CI on the latest head.

- Static 4m 3D broad-phase grid, sorted deduplicated IDs, oversized and over-budget fallback to linear candidates. Narrow phase unchanged. Unit oracle checks 1,000 boxes and 100 casts against full scan. Grid uses signed floor cells and swept character bounds, no canonical state.
- Jump: rising edge only, 4.5 m/s, no jump while crouched; sprint, stance, fixed tick retained. Recovery below loaded-world minimum rather than hardcoded Y=-20. No automatic stepping during upward jump.
- `c1` is a logical consumer only: checked signed cm and rebasing, AABB records shape 0, IDs/order/source hash matching, portal validation/ladder volumes, exact C1 11x11 tile top triangles via conservative solid prisms. It does not recompute or authenticate hashes, consume actual canonical bytes, or guarantee exact AABB triangle edge contacts. A01 common types and A03 type-10 exporter are still required. Pose sample excludes author/session/seq/flags; A08 supplies them and A01 encodes 141 bytes. Recovery is a discontinuity; reject over-limit velocities rather than silently clip.
- A05 legacy adapter and physical route harness: use a separate actual A05 checkout, no copied geometry or fake C1 IDs. Maps X,Y horizontal/Z up to C1 X,Z horizontal/Y up once; builds collision from generated plan, follows real portal waypoints, fails on blocked waypoint or wrong floor. Current API inspected at A05 936064c690a6c14da077ef46da25ec6779f15f18; not yet executed. Capture even failing CSV for diagnosis; no claim that route passes.
```sh
bash experiments/agent-07/run-a05-route.sh /path/to/actual/experiments/agent-05 > a05-route.csv
```
- Browser diagnostic: actual WASM ABI with no competing renderer; fixture only. A02 can consume `loadPhysics().cameraSnapshot()` for local eye/feet. A10 can own eventual remapping/focus and input. Browser tests and real building visualization still pending. Build and serve:
```sh
cd experiments/agent-07
cargo build --locked --release --lib --target wasm32-unknown-unknown
mkdir -p /tmp/a07-pages
cp web/* /tmp/a07-pages/
cp target/wasm32-unknown-unknown/release/strata_a07_controller.wasm /tmp/a07-pages/
python3 -m http.server 8080 --directory /tmp/a07-pages
# In another terminal, with Playwright/Chromium installed:
python3 web/smoke.py http://localhost:8080/ /tmp/a07-wasm.png
```
No publication workflow changed. A11/HQ should package only verified assets. No browser screenshot or new CI result claimed at authoring time. P1-13/14/15 and P8-05/09 remain open.

## Iteration 3: external scene ABI (S1 candidate, not an accepted route)

`web/scene.mjs` exports `createScenePhysics()` and `walkRoute()`. It instantiates the actual controller WASM; no renderer, no world generation. See [ABI.md](ABI.md) for precise schema, source verification responsibilities, error codes, camera/pose and event semantics. Unlike the old fixture-only diagnostic, scene load is transactional and refuses missing engineered terrain, WorldId/hash mismatch, unknown shape/material, missing component correspondence, duplicate IDs and mismatched shared tile edges. A01 canonical codecs/hash verification still required upstream. A05 legacy C1 world() remains source-compatible.

```sh
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
cargo build --locked --release --lib --target wasm32-unknown-unknown
node web/scene-smoke.mjs target/wasm32-unknown-unknown/release/strata_a07_controller.wasm
node web/s1-route.mjs target/wasm32-unknown-unknown/release/strata_a07_controller.wasm scene.json renderer-sources.json route.json out
```
The last command needs actual A03/A04/A05/A02 exports; no synthetic replacement. It saves CSV and summary even if the player stalls. The A05 legacy native harness now goes street -> apartment on floor 1 -> street and rejects recovery or discontinuity, but is not engineered S1. New Rust/Node WASM tests and route not executed in authoring environment. Previous A11 5256198 had 12 tests passing, strict clippy pass, fmt fail. Exact fmt hunks applied in f5d5496; latest changes need fresh A11 strict CI.

## Iteration 4 status

Job 142974925538 at 92ffee4: 15 Rust tests, native build, Clippy, WASM build, legacy CSV and Chromium diagnostic succeeded; only three rustfmt hunks in scene.rs failed. Applied exact CI diff in d9c7828. AS07/createScenePhysics v1 frozen for integration (no contract changes); tests now exercise actual external ABI in Chromium, and route runner/comparator use same tolerances as A05. See ABI.md. Strict CI and real S1 route remain separate gates; no generated-world traversal claim until producer package runs.
