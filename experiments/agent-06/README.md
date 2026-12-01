# STRATA A06 / Material atlas and decay experiment

Scope: P5-01, P5-02, P5-09; partial P5-08. Issue #7. This is a dependency-free experimental Rust library and native preview generator, not the production material API or a renderer replacement. No files outside this directory are changed.

## Reproduce

From repository root, with Rust/Cargo (edition 2021; Rust >=1.63 for array::from_fn):
```sh
cd experiments/agent-06
cargo test --locked
cargo run --locked --release -- /tmp/strata-a06 42
cargo run --locked --release -- /tmp/strata-a06-repeat 42
cmp /tmp/strata-a06/albedo.rgba /tmp/strata-a06-repeat/albedo.rgba
cmp /tmp/strata-a06/roughness.r8 /tmp/strata-a06-repeat/roughness.r8
sha256sum /tmp/strata-a06/{albedo.rgba,roughness.r8}
rustup target add wasm32-unknown-unknown
cargo build --locked --lib --target wasm32-unknown-unknown
```

Open /tmp/strata-a06/preview.html in a browser (offline). It uses the actual Rust-generated buffers; JS only decodes bytes and blits them. Three flat façades share geometry and seed but have different ages, maintenance and moisture. This is a material swatch/scale review, not a gameplay screenshot. For Chromium evidence:
```sh
chromium --headless --disable-gpu --no-sandbox --window-size=1200,1600 --screenshot=/tmp/strata-a06/preview.png file:///tmp/strata-a06/preview.html
```
Use --no-sandbox only in a disposable isolated CI runner; otherwise omit it. Inspect the result and archive it in A11 CI. No screenshot is included until a real generation and browser run succeed.

## Inputs and outputs / proposed handoff

- Input: visual seed u64 (not world ID), material, age 0..300 years, moisture/exposure/maintenance 0..1000, abandonment boolean. Invalid values rejected before allocation. Scenario array exactly three rows. Age saturates at 100 for the visual score. Scores are heuristic, not engineering calculations.
- Output: fixed 408 x 204 atlas, 6 columns (Concrete, PanelJoint, Asphalt, Steel, Glass, Paint), 3 rows. 64x64 texel interiors with 2-pixel periodic gutters, 68px stride. RGBA8 opaque albedo, row-major top-left origin, plus R8 roughness (0 smooth, 255 rough). Total raw payload 416160 bytes. Use nearest-neighbor and tile-local repeat; no unrestricted whole-atlas repeat, no mipmap claim. PPM/PGM for inspection, raw files for upload, embedded offline HTML.
- Same seed and material across rows preserves the spatial pattern while decay parameters change. Integer hash and arithmetic with explicit wrapping only in visual hash. VISUAL_VERSION=1. Hash is not cryptographic or canonical. Production adapter must derive visual seed from A01-approved semantic IDs/world version with a distinct visual stage, not mesh order.
- A02: propose tile_origin and dimensions, albedo/roughness channels, renderer-owned lighting/fog. No shader/mesh changes here; color-space and physical UV scale to be agreed (preview colors are display RGB; do not assume linear light).
- A04: history supplies construction age, maintenance and abandonment; environment supplies moisture/exposure. No independent invented historical timeline.
- A05: OpeningEvent is explicit input to opening_variant; None remains intact regardless of material score. This is a boundary illustration, not canonical event encoding, validation, structural simulation or collision geometry. A05 owns mesh/collider variants; authoritative events must come from agreed history/architecture contracts.
- Artistic direction: neutral concrete, dark asphalt, restrained oxide and dirty green-gray glass, lighter peeling paint. Fine and coarse integer noise, directional streaks and panel seam bands; no external assets. Texture source is original procedural code in this directory; no downloaded photos, fonts, third-party dependencies or license changes. Repository license remains owner decision.

## Validation / status

Tests cover invalid ranges, saturating monotonic age, maintenance and dry surfaces, fixed output size and alpha, seed reproducibility/variation, row order independence, periodic gutters and explicit semantic state, and HTML embedding. Local environment has no cargo/rustc; tests and screenshot generation are **not executed**. A11 requested to run native, WASM compile, repeat comparison and actual Chromium screenshot. WASM compile is not native/WASM byte equivalence; that requires an actual WASM execution harness after A01 contract. No production acceptance, performance claim or art approval.

Known limitations: no normals/height/AO, physical scale mapping, temporal weather simulation, structural collapse, vegetation/props or real 3D integration; directional streak fields and repeating tiles may show visual repetition. Glass is opaque in this fixture; renderer determines transmissive policy. No runtime GPU benchmarks. No migration or rollback required: isolated directory can be reverted without affecting prototype.

Next: validate CI and inspect real preview, agree A02/A05/A04 contracts, then add a separate production adapter PR after A00 accepts the workspace and interfaces. P5-03/04/05/06/07/10/11/13 remain open.
