# A02: experimental Rust/WASM pixel renderer
Agent A02, issue #6. Backlog P1-03..08, P1-16 instrumentation only. All production gates remain open.

Rust creates a bounded nonindexed interleaved fixture mesh (position, unit normal, grayscale albedo) and camera matrix. Browser glue copies vertex data once, sends uniforms per frame, and owns WebGPU/WebGL2 handles. Own WGSL and GLSL shaders, depth attachment, directional/ambient lighting, depth fog and 32-level grayscale. Canvas is the low-resolution framebuffer; CSS nearest/pixelated upscale. A single mesh batch is submitted per frame. WebGPU preferred, WebGL2 fallback on unavailable adapter, pipeline failure or device loss; explicit failure if neither works. WebGL2 context loss requires reload. No external runtime assets or game-engine libraries.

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
For a system Chromium use --chromium /usr/bin/chromium. Smoke captures actual screenshot and JSON under artifacts/ (ignored). It asserts Rust mesh loaded, triangle count, actual WebGL2 depth-order readback, pixelated scaling and resolution changes, nonblank screenshot and negative diagnostics. WebGPU depth attachment exists but GPU-specific readback test remains open. Browser smoke is not a benchmark; rAF intervals and CPU submission time are measured, not GPU elapsed time/FPS. Use software renderer only for smoke, not reference hardware. No hardware reference result yet.

## Reference route and limits
30-second orbit centered at [0,9,-31] meters, radius 64/79 m, elevation 12–22 m, 60° vertical FOV, near/far 0.2/260 m. Start at [0,17,52]. Five explicitly authored test panel-block descriptors (5/7/9 floors), terrain grid and flat engineered district, roads, floor seams, window panels and balcony slabs. No real historical world, interiors, collision, player controller or persistent state. All geometry/shaders original in this experiment; no external assets, no project licensing change. Rust dependency-free; lockfile committed.

## Status / integration
At authoring: local environment has Chromium/Playwright but no cargo/rustc; native/WASM tests, shader validation, screenshot and performance are unverified. A11 should add scoped CI for both build and smoke; WebGPU hardware validation separate. A00 to approve production MeshBatch contract; A03/A05/A07 mesh/collision representation; A06 material IDs; A10 canvas/input lifecycle. No world identity changes. Next: typed validated chunk-local batch, rebasing in i64 cm before float conversion, bounded uploads then seam-aware LOD/culling. Rollback: discard this isolated experiment; existing prototype untouched.
