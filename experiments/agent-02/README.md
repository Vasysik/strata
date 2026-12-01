# A02: experimental Rust/WASM pixel renderer
Agent A02, issue #6. Backlog P1-03..08, P1-16 instrumentation only. All production gates remain open.

Rust creates a bounded nonindexed interleaved fixture mesh (position, unit normal, grayscale albedo) and camera matrix. Browser glue copies vertex data once, sends uniforms per frame, and owns WebGPU/WebGL2 handles. Own WGSL and GLSL shaders, depth attachment, directional/ambient lighting, depth fog and 32-level grayscale. Canvas is the low-resolution framebuffer; CSS nearest/pixelated upscale. A finite fixture vertex buffer is divided into 100m draw ranges. Conservative frustum culling omits out-of-view ranges; WebGPU uses per-range aligned uniform slots, WebGL2 per-draw uniforms. WebGPU preferred, WebGL2 fallback on unavailable adapter, pipeline failure or device loss; explicit failure if neither works. WebGL2 context loss requires reload. No external runtime assets or game-engine libraries.

## Run (from repository root)
```sh
cd experiments/agent-02
rustup target add wasm32-unknown-unknown
cargo test --locked
cargo build --locked --release --target wasm32-unknown-unknown
node --check renderer.js
python3 -m http.server 8082
```
Open http://localhost:8082/ (localhost secure context). Force WebGL2 with ?backend=webgl. The deliberately unsupported diagnostic test uses ?backend=unsupported. Pause/reset reference orbit and switch internal resolution.

## Browser verification (second shell)
```sh
cd experiments/agent-02
python3 -m pip install playwright==1.51.0 pillow==11.1.0
python3 -m playwright install chromium
python3 smoke.py
# Optional, requires actual WebGPU device support:
python3 smoke.py --gpu
```
For a system Chromium use --chromium /usr/bin/chromium. Smoke captures actual screenshot and JSON under artifacts/ (ignored). It asserts Rust mesh loaded, triangle count, actual WebGL2 depth-order readback, pixelated scaling and resolution changes, nonblank screenshot and negative diagnostics. WebGPU has its own actual depth-order readback test when the backend initializes. Browser smoke is not a reference benchmark; it records 60 real rAF and CPU submission intervals, p50/p95 and adapter information; not GPU elapsed time/FPS. Use software renderer only for smoke, not reference hardware. No hardware reference result yet.

## Reference route and limits
30-second orbit centered at [0,9,-31] meters, radius 64/79 m, elevation 12–22 m, 60° vertical FOV, near/far 0.2/260 m. Start at [0,17,52]. Five explicitly authored test panel-block descriptors (5/7/9 floors), terrain grid and flat engineered district, roads, floor seams, window panels and balcony slabs. No real historical world, interiors, collision, player controller or persistent state. All geometry/shaders original in this experiment; no external assets, no project licensing change. Rust dependency-free; lockfile committed.

## Status / integration
Initial A11 run 46730327371 at 2393beda: WASM build and WebGL2 smoke passed, native tests and Clippy failed; artifact 15533362977. New commits address syntax and reported lints; results for new SHA must be checked separately. Local cargo/rustc unavailable. A11 should add scoped CI for both build and smoke; WebGPU hardware validation separate. A00 to approve production MeshBatch contract; A03/A05/A07 mesh/collision representation; A06 material IDs; A10 canvas/input lifecycle. No world identity changes. Next: typed validated chunk-local batch, rebasing in i64 cm before float conversion, bounded uploads then seam-aware LOD/culling. Rollback: discard this isolated experiment; existing prototype untouched.

## Iteration 2 / C1 adapter and Pages packaging

Logical C1 subset in src/c1.rs (not a competing canonical codec): indexed cm vertices, source digest, chunk key/origin, ordered index spans, strict MaterialId 1..6; checked i128 rebasing before float conversion; exact 11x11 tile and 200 C1 triangles; optional 40-triangle planar-only LOD preserving all 40 boundary edges. Nonplanar tiles remain LOD0. A05 adapter extrudes supplied sorted solid AABBs (no separate facade openings); only in-chunk S1 solids accepted, spanning solids and world-edge clipping await producer contract. Trusted source hash must be supplied by upstream A01/A03/A05, no independent hash implementation. Terrain span component identity awaits A00/A03 confirmation. Mixed triangle material rejected by this flat albedo renderer.

Demo now uses C1 TerrainTile adapter with synthetic test heights and explicit sentinel hashes, not A03 canonical output. Old facade fixture retained; real A05 and A06 outputs not yet connected. Chunk grouping by triangle centroid is a render-only temporary step; AABB includes entire triangle, including cross-bin geometry. Static mesh upload capped at 8 MB (decimal); no streaming/eviction yet. Dynamic LOD switching for nonplanar terrain not implemented. Free-camera mode (WASD/QE/drag) is render-only, no collision, not A07 physics. Use ?cull=off for uncull comparison. WebGPU smoke exercises actual device.destroy() fallback to WebGL2 (not yet verified on a runner). Culling is tested by pixel-exact comparison of the same paused view with culling disabled. WebGPU smoke must use --gpu; --software-webgpu only explicitly labeled software evidence.

Build relocatable Pages payload, without changing shared workflow or deploying:
```sh
python3 package_pages.py /tmp/strata-a02-site
cd /tmp/strata-a02-site
python3 -m http.server 8082
```
Open http://localhost:8082/?packaged; Pages uses relative strata_a02.wasm automatically. build.json records source SHA and payload hashes. A00/HQ #25 owns publication. No public deployment in this branch.

WebGPU runtime CI candidate: `python3 smoke.py --gpu --software-webgpu` on a supported Chromium software adapter; no hardware claim. The same test with `--gpu` alone requires WebGPU and does not allow silent fallback. Both backend tests include GPU depth readback and screenshot/culling comparison. A11 should attach PNG/JSON even when other checks fail.
