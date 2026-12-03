# STRATA A06 / Material atlas and decay experiment

Scope: P5-01, P5-02, P5-09; partial P5-08. Issue #7. This is a dependency-free experimental Rust library and native preview generator, not the production material API or a renderer replacement. No files outside this directory are changed.

## Reproduce

From repository root, with Rust/Cargo (edition 2021; Rust 1.85.1 (pinned, aligned with A01)):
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
- Output: fixed 408 x 204 atlas, 6 columns (Concrete, PanelJoint, Asphalt, Steel, Glass, Paint), 3 rows. 64x64 texel interiors with 2-pixel periodic gutters, 68px stride. RGBA8 sRGB opaque albedo, row-major top-left origin, plus R8 linear roughness (0 smooth, 255 rough). Total raw payload 416160 bytes. Use nearest-neighbor and tile-local repeat; no unrestricted whole-atlas repeat, no mipmap claim. PPM/PGM for inspection, raw files for upload, embedded offline HTML.
- Same seed and material across rows preserves the spatial pattern while decay parameters change. Integer hash and arithmetic with explicit wrapping only in visual hash. VISUAL_VERSION=2 (runoff, fading and registry revision; previous visual hashes intentionally change). Hash is not cryptographic or canonical. Production adapter must derive visual seed from A01-approved semantic IDs/world version with a distinct visual stage, not mesh order.
- A02: propose tile_origin and dimensions, albedo/roughness channels, renderer-owned lighting/fog. No shader/mesh changes here; color-space and physical UV scale to be agreed (preview colors are display RGB; do not assume linear light).
- A04: history supplies construction age, maintenance and abandonment; environment supplies moisture/exposure. No independent invented historical timeline.
- A05: OpeningEvent is explicit input to opening_variant; None remains intact regardless of material score. This is a boundary illustration, not canonical event encoding, validation, structural simulation or collision geometry. A05 owns mesh/collider variants; authoritative events must come from agreed history/architecture contracts.
- Artistic direction: neutral concrete, dark asphalt, restrained oxide and dirty green-gray glass, lighter peeling paint. Fine and coarse integer noise, directional streaks and panel seam bands; no external assets. Texture source is original procedural code in this directory; no downloaded photos, fonts, third-party dependencies or license changes. Repository license remains owner decision.

## Validation / status

Previous exact head e46edb3468a8ac3168e3a3aeceeb8f7a4b04b425: [A11 run](https://github.com/Vasysik/strata/actions/runs/46730327371/job/142939595259), six tests, native build, WASM library build and raw atlas repeat succeeded; fmt and strict clippy failed. [Actual prior artifact](https://github.com/Vasysik/strata/actions/runs/46730327371/artifacts/15533910941). The observed rustfmt diff has been applied; both chunks_exact(4) lints replaced with as_chunks::<4>(). New changes need fresh CI.

Tests cover invalid ranges, saturating monotonic age, maintenance and dry surfaces, fixed output size and alpha, seed reproducibility/variation, row order independence, periodic gutters and explicit semantic state, and HTML embedding. Local environment has no cargo/rustc and DNS access to GitHub is unavailable; new tests and screenshot generation are **not executed locally**. A11 requested to run native, WASM compile, repeat comparison and actual Chromium screenshot. WASM compile is not native/WASM byte equivalence; that requires an actual WASM execution harness after A01 contract. No production acceptance, performance claim or art approval.

Known limitations: no normals/height/AO, physical scale mapping, temporal weather simulation, structural collapse, vegetation/props or real 3D integration; directional streak fields and repeating tiles may show visual repetition. Glass is opaque in this fixture; renderer determines transmissive policy. No runtime GPU benchmarks. No migration or rollback required: isolated directory can be reverted without affecting prototype.

Next: validate CI and inspect real preview, agree A02/A05/A04 contracts, then add a separate production adapter PR after A00 accepts the workspace and interfaces. P5-03/04/05/06/07/10/11/13 remain open.


## Iteration 2: C1 art-gallery adapter (P5-01/02/06/08/09/10/11, experimental)

C1 section 3 type 8: explicit u16 IDs 1 Concrete, 2 PanelJoint, 3 Asphalt, 4 Steel, 5 Glass, 6 Paint; zero and unknown rejected. Atlas columns = ID - 1. Fixed 408×204 RGBA8 sRGB and R8 linear roughness, nearest sampling in 64×64 interior with 2px gutters. No alpha holes, mipmap or collision changes. A01 owns common MaterialId and stage 0x80000001 render-only sample; pass its approved visual sample as seed in S1. Current CLI seed 42 is fixture-only. A02 owns UV and renderer, gallery uses a 2.5m tile solely for review, not a production scale decision. VISUAL_VERSION=2 changes old cosmetic hashes intentionally.

New Rust output environment.csv (vegetation/cloud/fog/rain, each 0..1000). These are deterministic heuristic *render-only* proxies, not dynamic weather simulation or canonical historical events. Gallery vegetation is bounded decorative crossed triangles along ground perimeter, not physical blockers. Static rain overlay is switchable, no motion required; fog and cloud preview are switchable. No structural geometry is removed without A05's explicit event/plan. P5-03/04 remain open until real plan changes, portal/collider consistency and A07 traversal.

### Build comparative gallery with producer data

Use separate checked-out directories at these exact historical experiment SHAs (not moving heads): A04 ccb8ffa5f021a6d82226cf12fa5c37c69d3598a0, A05 0210df76a9f3f9566eaf3551da5a116e5cdcbbbb. The legacy outputs are not C1 canonical records. Example from a clone of Vasysik/strata; no checkout of someone else's working branch:
```sh
git worktree add --detach /tmp/strata-a04 ccb8ffa5f021a6d82226cf12fa5c37c69d3598a0
git worktree add --detach /tmp/strata-a05 0210df76a9f3f9566eaf3551da5a116e5cdcbbbb
cargo run --locked --release --manifest-path /tmp/strata-a04/experiments/agent-04/Cargo.toml -- json > /tmp/a04-history.json
cargo run --locked --release --manifest-path /tmp/strata-a05/experiments/agent-05/Cargo.toml -- /tmp/a05-buildings
cd experiments/agent-06
python3 gallery.py /tmp/a04-history.json /tmp/a05-buildings/parcel-102/building.obj /tmp/a06-gallery --ages 1 35 70 --moisture 750 --exposure 850
python3 capture_gallery.py /tmp/a06-gallery/index.html /tmp/a06-gallery/screens
```
Capture requires Python Playwright + Chromium installed (A11 CI). It checks actual WebGL pixels and page errors before saving comparison.png, neutral.png, reverse-angle.png. If history has no surviving panel event, fail explicitly instead of substituting synthetic history.

Gallery reads real A04 snapshot maintenance and final decay signal, checks predecessor lineage, and passes three explicit age labels and environment inputs to Rust. Age labels, moisture and exposure are review parameters, not inferred epoch durations or actual A03 climate. It uses actual A05 exported OBJ triangles, maps legacy concrete/metal balcony-rail groups to IDs 1/4 (as the pinned exporter omits material IDs), and adds only display asphalt ground/vegetation. No new building generator; no filled windows or invented structural damage. The A04 legacy event ID is NOT A05 parcel-102: this is a controlled comparison with one geometry and a separate real history, not a verified canonical parcel join. Source input SHA-256 values displayed in gallery. Actual C1 integration must match same history/parcel/building IDs and source hashes; request exact shared exports from A04/A05 and A01-approved visual sample.

Output /tmp/a06-gallery/index.html is self-contained with real generated bytes and mesh; no external libraries/network, relative assets not needed. It can be staged as experiments/a06/index.html by HQ after A11 review, not deployed from this branch. WebGL2 only; unsupported is explicit. No FPS claims or production renderer replacement. Old flat preview.html remains for A11 compatibility and shows the same generated input bytes.

### Acceptance status
- P5-01/02/09: improved implementation, new CI required.
- P5-06/10/11: bounded experimental cosmetic controls and browser rendering, no performance/transition acceptance yet.
- P5-03/04/05/07/13: still open. No completed common backlog tasks.
- Actual screenshots for this revision still require the producer builds and A11 run. Do not present this source or previous screenshots as latest gallery evidence.


### C1 matched gallery (preferred S1 review, not yet executed)

A04 #13 at 955ad4707a11c9cdf058edde295008923d302f68 supplies a04-s1-v2 history.json (actual age_years, maintenance, abandoned, event lineage, parcel IDs). A05 #24 at f7fe86f4af01bfb241329c069ee655237e07be26 supplies building.c1, mesh-source.csv, metadata.txt. A11/HQ must generate both against the same A04 development manifest and final selected panel-nine parcel; the A05 CLI must receive the exact WorldId, parcel/history/road IDs and grade values. Request manifest bytes from A04 or A01 (no second manifest encoder). Current A04 provisional terrain/dev manifest is not approved production S1; A05 controller/terrain evidence is separate. Once exports exist:

```sh
cd experiments/agent-06
python3 -m unittest -v test_c1_gallery.py
python3 gallery.py /tmp/a04-s1/history.json /tmp/a05-s1 /tmp/a06-s1 --c1 --moisture 750 --exposure 850 --seed 42
python3 capture_gallery.py /tmp/a06-s1/index.html /tmp/a06-s1/screens
```

No --ages in C1 mode; actual producer ages only. Moisture/exposure are explicit visual fixture inputs until A03 climate handoff, seed 42 is fixture-only (replace with A01 visual sample). The adapter verifies same world/parcel/history, final abandonment, lineage to build, increasing ages, C1 record type-4 hash and exact CSV component prefix/material IDs. It only audits that prefix, not a second canonical record codec or validator for rooms/portals. Art viewer limit 8192 components, fail explicitly above limit; extrusion is display-only from A05's exact C1 local AABBs and never changes canonical plan. No fallback to legacy on C1 mismatch. All three rows use the same validated final geometry to isolate appearance; this is not historical geometry reconstruction. A02 remains owner of production mesh generation and rendering. 


## Iteration 3: actual A02 renderer integration candidate

Previous A11 job 142953315340 at 3494251271ef466fd08e86affb2204d9a1baf75d: 9 Rust tests, native/WASM build, clippy, byte-repeat passed; fmt failed. Applied exact remaining fmt diff, removed slice::as_chunks dependency and pinned Rust 1.85.1 (same as A01). New exact-SHA strict CI still required. Visual version 3 adds localized damp concrete/paint/joints and roughness variation; changes visual hashes only.

### Shared C1 producer data (no fixture fallbacks)

A01 common records are available beginning at 0445e34ec7ee1d6a59dbf99d1f93dc04780723ba. The S1 bridge uses strata_world::records::{MaterialId, visual_seed, BuildingPlan, TerrainQuery, ParcelPlan, HistoryGraph, TerrainTile} directly, plus A01 Manifest verification. The local experimental enum is only a palette selector mapped exhaustively from the shared MaterialId; it does not define another canonical encoding. The bridge validates the full producer records and matching world, parcel/history, final epoch, query location/grade and selected tile set; uses the exact A03 moisture and actual A04 operation ages, maintenance and abandonment; derives C1 visual seed using shared A01 function, version 3, slot 0. No user-specified seed, age or moisture on this path. Exposure is still an explicit visual-only review parameter pending A03 agreement. C1 data and geometry must be produced first by A00/A01/A03/A04/A05/A11.

Run against exact reviewed checkouts and producer files (paths below are placeholders for A11 artifact locations, not claims that the files already exist):
```sh
cd experiments/agent-06
cargo test --locked
cargo fmt --all -- --check
cargo clippy --locked --all-targets -- -D warnings
cargo build --locked --lib --target wasm32-unknown-unknown
python3 -m unittest -v test_c1_gallery.py
node integration/materials-test.mjs
bash integration/build-seed.sh /tmp/a01-checkout /tmp/a06-bridge
python3 integration/build_package.py \
  /tmp/s1/history.json /tmp/s1/handoff.json \
  /tmp/s1/building.c1 /tmp/s1/selected-terrain-query.bin \
  /tmp/s1/selected-parcel.bin /tmp/s1/history-selected-region.bin \
  /tmp/s1/manifest.bin /tmp/s1/S1-GENERATOR-v1.txt /tmp/s1/S1-PARAMS-v1.txt \
  /tmp/a06-bridge/visual-seed /tmp/a06-package \
  --exposure 850 --tiles /tmp/s1/tile-engineered-*.bin
```
Use actual A11 file names, selected-region HistoryGraph and all and only engineered tiles in the selected A04 handoff. Query record type 1 is the natural layer at the selected parcel center in final epoch, not a TerrainTile. Manifest commitments verified by A01; actual artifact manifest file contents must also be verified by A11 against checked-out generators. Matching JSON snapshots and records must come from the same A04 build. The bridge refuses mismatch, missing files, unverified digests, unknown material, or inconsistent age/geometry. No invented C1 records. Legacy standalone gallery remains additional art review only.

### Render the real A02 code
The A02 branch at 1638f1c998f221b7d49d0b4d3553eb580b91370d added createRenderer(canvas,{scene,camera,wasmUrl,backend}), replaceScene, getStats and source hash diagnostics. The A06 review page imports that exact unmodified renderer and its records module. A02 projects real BuildingPlan/TerrainTile bytes and uploads actual atlas bytes. Both views use identical A04 selected street approach camera and producer records; baseline is a flat average of each same material tile (no spatial details), after is actual A06 texture. A02 owns mesh, camera, shaders, draw loop, lighting and GPU resources. No A06 replacement renderer in this integration harness. Stage only with tested compatible A02 commit:
```sh
python3 integration/stage_review.py /tmp/a02-checkout /tmp/a06-package /tmp/a06-review \
  --expected-sha 1638f1c998f221b7d49d0b4d3553eb580b91370d
python3 -m http.server 8086 --bind 127.0.0.1 --directory /tmp/a06-review
# in another shell:
python3 integration/capture_a02.py http://127.0.0.1:8086/ /tmp/a06-review /tmp/a06-review-screens
```
The Chromium harness checks same WorldId, source hashes, camera, triangle count, GPU mesh size/backend; actual atlas payload size 416160 bytes, both expected digests, depth probe and nonblank pixels, and measurable screenshot pixel difference. Writes a02-before.png, a02-after.png, comparison.json only when actually rendered. These captures are not yet obtained. A02 uses 1m repeat in current renderer; A06 agrees as S1 review scale, not a universal art standard. A02 current shader uses approximate gamma 2.2 (sRGB bytes handed off correctly); exact sRGB decode/linear lighting and material-specific scale are renderer-owned follow-ups. Fixed overcast/fog are renderer-owned, A06 packages environment fields for later use.

The standalone material atlas stores all 3 historical rows; actual S1 renderer uses final row 2. All six C1 materials remain available, but the currently authored building may contain only concrete and steel and not demonstrate glass/paint/seams unless A05 assigns those material IDs or A02 applies an agreed cosmetic overlay without altering semantic plan. This is not a claim that all six are in scene.

### A10 acoustic handoff
acoustics.json includes source-linked WorldId, BuildingId, plan hash; material absorption low/mid/high permille and synthetic footstep center Hz/decay, room IDs and exact A05 local AABB, derived volume/surface area and bounded empty-hard-surface RT60 hint. These are heuristic art/audio hints, not acoustic measurements; no room-type or surface-composition inference. A10 owns mixer, transitions and actual portal occlusion; A07 supplies player position. No collision or network changes.

### Observed local evidence
Node 22.16.0: exact Git blob IDs verified for a02_materials.mjs (916cafb55d096acfb79436f02c500b96814c2cc7) and materials-test.mjs (a1bc58519689b771b48fc900356c160f3f890490). node --check and node materials-test.mjs both passed: expected IDs, registry/seed, negative UV, exact digests, overlong/tampered input rejection, neutral baseline and immutable source. This test uses synthetic buffer fixtures only; not a Rust or GPU test.
Current local cargo/rustc unavailable and direct GitHub DNS unavailable; real S1 producer records and latest exact-SHA CI not available here. A11 staged run 46738207301 stopped on unfrozen shared dev manifest parameters; no fake in-scene screenshot or Pages publication. A11 must refresh exact pins, generate verified producer files, run bridge/package/stage/capture, upload results, and only then HQ may publish. Nothing merged and no production backlog closed.

## Iteration 5 — production port (feature freeze)

A00 authorized minimal production move. Frozen reference: e255a8d972c0489aa69e8edafb41bdda08b0c590, A11 job 142981095263, verified Pages diagnostic candidate artifact 15538347120. The algorithm source is now crates/strata-decay/src/algorithm.rs, exact Git blob dac6d857ce6684763a672a460ba1a690451fce11 from the frozen experiment. No changes to v3 equations, material registry, scenario defaults, explicit opening event mapping, atmosphere or texture output. The experimental lib.rs only imports that one source by relative path, so the existing standalone Cargo.lock and CLI/gallery stay compatible. Stage both directories in isolated QA. Do not copy the algorithm into another source. Historical e255a8d remains the already verified gallery reference; no public deploy by A06.

Production crate uses root workspace dependencies strata-core and strata-world (A01 owned). c1.rs holds shared MaterialId palette mapping and selected_seed validation moved from integration/visual_seed.rs; actual manifest decode/hash and JSON/record export remain CLI glue. No dependency on architecture, history or terrain crates: their common C1 records are inputs. No nested workspace, no independently generated canonical codec. The production library also tests the exact v3 fixture SHA-256 from the green A11 run. Root workspace membership and actual Cargo-generated root Cargo.lock are intentionally not edited by A06. A01/A11 must stage all real production roots then regenerate/check lock with Rust 1.85.1, review and commit root changes through A01. Existing independent experiment Cargo.lock remains byte-identical; no fabricated checksum.

Required production gate in assembled locked workspace:
```sh
cargo +1.85.1 metadata --locked --format-version 1
cargo +1.85.1 fmt --all -- --check
cargo +1.85.1 test --locked -p strata-decay
cargo +1.85.1 clippy --locked -p strata-decay --all-targets -- -D warnings
cargo +1.85.1 build --locked -p strata-decay --target wasm32-unknown-unknown
# from the assembled A06 directory:
bash integration/build-seed.sh /path/to/assembled-root /tmp/a06-bridge
```
The bridge now requires the production crate in the actual locked workspace, rather than linking the experimental crate. Run the existing independent ten Rust tests, strict fmt/clippy, Python/Node tests and real Chromium flat gallery separately. Confirm seed42 fixture RGBA SHA256 3c402c1c70942e9b3406a7ceeada68d1debce095fa63beffe82f20f9700b5dcd; roughness c0d3c557b6a6af9eb681bf36c4fe1aec67c5d1192d480f4c53382597e34464bf. Golden fixture is regression evidence, not an actual S1 seed or parcel. New genesis source closure must be reviewed by A00; moving committed source changes commitments/WorldId, not permission to shop for seed or reuse old hashes.

Source inventory for A00: crates/strata-decay/Cargo.toml, src/lib.rs, src/algorithm.rs, src/c1.rs; experiment compatibility Cargo.toml, Cargo.lock, src/lib.rs, src/main.rs, rust-toolchain.toml; integration/visual_seed.rs, build-seed.sh, build-query.sh, selected_query.rs, build_package.py, acoustics.py, route_cameras.py, plus c1_gallery.py (history rows and checks). Browser rendering/staging/capture assets and tests are review-only inputs; include them in QA provenance, not an invented canonical generator. A00/A01 choose final approved semantic closure and parameters; full exact inventory is supplied in PR comments. The actual S1 material, A02 before/after, route legibility and A10 acoustics still require verified producer records and CI. No artistic expansion or geometry mutation.

## Iteration 6 — A02 #28 compatibility and evidence (no new art)

Production algorithm remains byte-identical to frozen e255a8d, Git blob dac6d857ce6684763a672a460ba1a690451fce11. A01 #26 merged with 8 production members; diagnostic 46748157242 / job 143003574791 generated real lock, locked metadata, build, 38 tests, clippy PASS; whole-tree fmt FAIL in A03/A04 and original committed lock stale. A01 follow-up #29 owns the exact committed lock and formatting. No manifest may be generated before A00 approved complete successor closure and actual locked CI. A06 does not edit production workspace. Frozen isolated flat Pages candidate e255a8d remains artifact 15538347120; new S1 comparison is a separate package.

A02 #28 pin 18a398a3ff513790b8057f233fba9f854c0cb143 implements piecewise sRGB decode/encode in GLSL/WGSL, raw R8 linear roughness, world-origin BigInt modulo before float conversion, and actual WebGL2 GPU readback of buffers and atlas. Review page calls actual renderer.auditGpu() for each neutral/textured capture; both byte digests must match expected version, independently exported A05 native GPU batch SHA256/count/origin/kind/source hash must match exactly, material counts and world/plan/tile catalog must match. No substitution by getStats alone. JS UV phase checks actual batch origins, negative coordinates and shifted origins; these are CPU input/phase checks, not a proof of shader pixel continuity or exact rendered color. A02 owns shader validation; manual review of route legibility required after screenshots.

Run only after A00 approved official manifest and actual A03/A04/A05 outputs. Use the actual A04 selected terrain query, selected parcel, region HistoryGraph and exact A05 BuildingPlan. For integrated review pass --route-dir <A05 output> and --tiles with all and only A05 terrain-tiles.csv records (actual A03 engineered bytes). A04 mandatory heights must match; any additional A05-selected tiles are accepted only with the full matching native A05/A07 route catalog, no independent expansion. Require actual passed base route, interior trace cameras. Generate v3 atlas/acoustics using existing build_package.py and actual production bridge. Next run A02 stage_s1.py on same producer artifacts. Stage A06 review from its verified output:

```sh
python3 -m unittest discover -s integration -p 'test_gpu_evidence.py' -v
python3 integration/stage_review.py /tmp/a02-exact-checkout /tmp/a06-package /tmp/a06-review \\
  --expected-sha 18a398a3ff513790b8057f233fba9f854c0cb143 \\
  --a02-package /tmp/a02-s1
python3 -m http.server 8086 --bind 127.0.0.1 --directory /tmp/a06-review
# Separate shell, actual browser:
python3 integration/capture_a02.py http://127.0.0.1:8086/ /tmp/a06-review /tmp/a06-screens
```

Stage verifies identical record sets and exact bytes, manifest, atlas, acoustic identity/digest, pinned JS source and A02 build hashes; uses already built actual A02 WASM supplied by A11 from same pinned checkout. It embeds independent expectedBatches and hashes the complete staged package. A11 must verify WASM build provenance (not just the output hash). Capture refuses missing interior viewpoints, actual GPU readback unavailable, mesh/atlas mismatch, empty canvas or unchanged pixels. Outputs eight actual before/after PNGs + comparison.json with GPU audit and phase evidence if all views run; manual_legibility stays pending, not automatically passed. No screenshot or new actual S1 generation claimed before gates pass. No seed/threshold change, no art expansion, no geometry change, no Pages deploy by A06.
