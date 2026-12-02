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

## Iteration 3 — shared browser API and real S1 producer path

Toolchain follows A01: Rust **1.85.1** (local rust-toolchain.toml and Clippy MSRV), no newer slice APIs. Actual intermediate CI: SHA 3bab3181520076a395dc039a18d5e3913b19f5fd, run 46737609755 job 142965652509: 11/11 tests, native build, Clippy -D warnings, WASM build and WebGL2 fixture smoke PASS; two rustfmt differences fixed in subsequent revision. Artifact 15536941504 is the fixture, NOT integrated geometry. New head must be checked independently.

### A10 integration
```js
import {createRenderer} from "./renderer.js";
import {loadScene} from "./scene-loader.mjs";
import {cameraFromA07} from "./camera.mjs";
const {scene,camera} = await loadScene("./scene.json");
const engine = await createRenderer(canvas,{
  wasmUrl:"./strata_a02.wasm",scene,camera,backend:"auto",
  onCanvasChanged: next => { /* A10 rebinds input to next */ },
  onStatus: message => console.log(message)
});
// Each A10 frame, after A07 advances its actual controller:
engine.setCamera(cameraFromA07(scene.worldId, physicsFrameOriginCm,
  physics.cameraSnapshot(), yawCentidegrees, pitchCentidegrees));
engine.setQuality(320); // or 640
engine.pause(true); engine.pause(false);
await engine.replaceScene(scene); // same WorldId only, verified before upload
console.log(engine.getStats()); // actual renderer, depth probe, draws, bytes, rAF intervals
engine.dispose();
```
No keyboard or physics listeners in external mode. A10 owns lifecycle/input/physics and must rebind the canvas after WebGPU fallback. A07 owns frame origin, eye height, and live collision. Camera API uses absolute integer cm (BigInt, safe integer, or decimal string), yaw zero toward -Z, positive toward +X; pitch up positive, centidegrees. Actual matrix clamps pitch near poles to avoid singularity. World change requires disposal and recreation. Only one async scene replacement at a time; rejection keeps the previous scene except genuine device/context loss. No arbitrary callbacks trusted as authority.

Scene object: {worldId,manifest:Uint8Array(160),records:[{kind:4|10,bytes:Uint8Array,sourceHash:hex64}],atlas:{worldId,sourceHash,albedo:Uint8Array(332928),roughness:Uint8Array(83232),albedoSha256,roughnessSha256,row:0|1|2}}. External MeshBatch type6 may be supplied instead of its source projection with {kind:6,bytes,sourceHash,source:{kind:4|10,bytes}}; the referenced source bytes are independently hash-checked. No type6 mesh can establish the semantic source by self-asserting a digest. Matching digest alone is not proof every external triangle reproduces the source: producer review/mesh-collider parity remains required. Do not mix direct source and its duplicate batches. Source records use verified C1 prefix; WebCrypto recomputes exact WorldId and source hash, Rust checks bounds, indices, spans, materials and converts geometry. The projection is a temporary read-only adapter, not an alternative A01 canonical writer; replace with A01 common codecs after integration approval. Terrain span uses actual ChunkId domain. Renderer rejects mismatched world or atlas source. Browser requires HTTPS or localhost secure context.

A05 must call `clip_solids(chunk, origin, source_hash, &[WorldSolid], limits)` with original global component bounds (not preclipped min/max). It omits artificial split caps; does not boolean-union distinct overlapping original components. Existing `solids_mesh` remains legacy compatibility only. A06 actual atlas layout 408x204, RGBA8 albedo and R8 roughness, 64px interior/2px gutter/68 stride; registry 1..6; nearest tile-local 1m repeat, approximate gamma conversion, flat-normal ambient/directional lighting and fog, roughness modulation (not physical PBR). This is an S1 review material implementation, not art acceptance.

### Build actual S1 browser review from staged outputs

A11/HQ stage exact producer SHAs and build real artifacts. No source fixture fallback:
```sh
cd experiments/agent-02
cargo +1.85.1 fmt --all -- --check
cargo +1.85.1 test --locked
cargo +1.85.1 clippy --locked --all-targets -- -D warnings
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown
python3 stage_s1.py /path/manifest.bin /path/generator.txt /path/params.txt \
  /path/a04/handoff.json /path/a03-output /path/a05-building /path/a06-material-package \
  /tmp/a02-s1 --wasm target/wasm32-unknown-unknown/release/strata_a02.wasm
python3 -m http.server 8082 --directory /tmp/a02-s1
# second shell
python3 s1_smoke.py http://localhost:8082/ /tmp/a02-s1-evidence
python3 s1_smoke.py http://localhost:8082/ /tmp/a02-s1-gpu --gpu --software-webgpu
```
A03 export must supply west/east-1.bin and CSV hashes, actual shared manifest; A04 handoff actual grade/selected parcel/approach; A05 building.c1 and collider CSV with matching source hash; A06 material-atlas.json and atlas binaries from actual building/history. Exact generator and parameter commitments verified before staging. A03/A04 engineered sample parity and selected tile seams checked. Output first-person review from actual A04 approach, optionally actual recorded A07 controller positions; NOT live physical traversal or a finished game. A10 uses the same engine and drives real A07 camera. S1 browser test requests actual screenshots, negative hash/world rejection, replacement, pause, quality, pixel-identical culling, chunk crossing, memory counters and short measured frame samples. No combined screenshots or metrics until successful actual execution.

Bounded static scene <=64 ranges / 8 MB vertex data, 416160 bytes atlas; replacement can transiently retain both old/new allocations. No unbounded streaming or full-world cache, no GPU elapsed or physical hardware benchmark. Planar-only LOD; nonplanar tiles remain exact C1 triangles. Separate distinct overlapping solids may still have internal geometry, no geometry union. Latest A11 staged run 46737609937 is blocked before real A05 export; do not promote fixture. A11 should refresh immutable pins and use this entrypoint when upstream gates pass. Public Pages deployment remains HQ-owned.

## Post-acceptance S1 compatibility (separate PR, not the frozen fixture)
The accepted #16 at 8362157 stays unchanged. stage_s1.py now selects precisely A05 terrain-tiles.csv, verifies byte/hash equality against actual A03 layer 1, checks A07 physics-scene.json fields and source catalog, and checks every A05 native MeshBatch and stream descriptor. No independently added neighbors. Direct TerrainTile projection is LOD0 for exact A05 triangle/stream parity; planar simplification remains available in Rust but not enabled for this S1 route.
External shaders use exact piecewise sRGB decode/encode (linear roughness), world repeat phase from Euclidean integer cm modulo 100 before float conversion; no geometry or seed changes. Legacy grayscale branch unchanged. `engine.auditGpu()` is explicit WebGL2-only actual buffer and texture readback, not inferred from sourceHashes. It returns worldId, backend, revision, meshBytes, per-batch sourceHash/origin/count/stream SHA256/material histogram and both atlas SHA256s. A11 must compare with A05's exact native batch bytes and atlas hashes; s1_smoke.py does so. WebGPU shader compatibility is separate and GPU readback there is explicitly unsupported; no S1 acceptance claim. A10 should use audited source catalog to bind A07, then execute real continuous route. Actual producer artifacts and new CI required. Standalone publication uses accepted exact #16 package, not this PR until verified.

## World streaming (successor development, frozen 004 unchanged)
`createWorldStream({renderer,scene,index,fetchTile,radius:3})` drives the existing renderer with the actual A07 eye. `loadTerrainIndex(url)` loads an A03 immutable index + bounded per-tile fetcher; `stage_stream.py` packages all 3200 actual 004 engineered tiles, checks all original hashes and shared edges. A10 invokes update on camera movement; the adapter only schedules on chunk changes, pins the full collision scene, cancels stale fetches, verifies exact C1 hashes/epoch/grid/seams, and keeps <=96 cached 1057-byte records, <=64 active records; existing GPU bounds still apply. `auditCollision()` first reads the *actual* full GPU buffer, verifies original collision ranges and returns only the initial collision catalog; full `renderer.auditGpu()` reports visible surroundings too. No physics expansion/teleport, no new WorldId. Landscape fog is opt-in via `landscape:true` in createRenderer, unchanged default 004 shading. Distant tiles request planar-only Rust LOD1 (40 triangles instead of 200, all 40 edge segments retained); nonplanar tiles remain LOD0, collision set always LOD0. Further worker/mesh-buffer reuse gates remain open. GL atlas reused on same-byte transitions, but mesh is still fully replaced (not per-chunk GPU residency). Multi-plan projection and audit allow explicitly scoped A06 district atlas descriptor {scope:"district-v1",sourceHashes:[...]}; local render-only proposal pending A00/A06 review, no new canonical type or implied approval. District buildings must come from actual A05 multi-lot producer; never synthesize copies. Current A07 remains one-plan physics, so dense multi-building traversal cannot be claimed yet.

### A00 CITY_SUCCESSOR readiness (consumer API)
Use A01 #40 canonical admission and A03 #37 terrain pages for the successor. The A02 `world-stream.mjs` / `stage_stream.py` pair is ONLY the immutable 004 visual-regression adapter, not a competing production loader. A10 supplies verified C1 records, independent source catalog, approved material binding and monotonically increasing generation:
```js
const ready = await renderer.prepareScene(spec, {generation, expectedCatalog, signal});
 // Old GPU scene stays drawable. Verify A05 stream hashes/ranges against ready.audit.
 // Stage A07 on exactly the near sources, no movement into unloaded coverage.
 renderer.commitScene(ready.generation); // synchronous, at A10 coordinated tick boundary
 // or renderer.abortScene(ready.generation); // discard staged GPU resources
```
Only one prepared WebGL2 set at a time; current and staged each bounded by existing 8MB vertex / 64 range limit; identical texture bytes are shared, abort frees nonshared buffers. Stale generations, mismatched source catalog and cancelled jobs rejected. This API never mutates physics; A10 must coordinate both consumer readiness and safe boundary. Transactional WebGPU is explicitly unsupported. 004 visual regression uses these same prepare/commit calls but does not expand the fixed A07 collision set.

## DEV-CITY-v1 renderer intake (A01 #40 6ca5d952)
Stage the exact A01 `development.mjs` and `strata_web.wasm` from artifact 15558908868 (or approved ARM counterpart). A02 opens its actual codec, validates type4 plan, type6 mesh (independent DEV meshHash), optional type7 collider (independent colliderHash), and projects only schema2 type6 via separate Rust projection ABI. No C1 prefix rewriting. A01's current dual-context contract: source manifest/type10 natural layer0 remains exact C1, development descriptor/contextId separate. A00/A07 must approve this dual-context integration before city use; do not use old engineered layer1 as successor geometry.
`scene.worldId` is the local render camera key (=contextId for DEV), not a public WorldId. `development:{contextId,sourceWorldId,context:Uint8Array,wasm:Uint8Array,colliders:[{kind:7,schema:2,sourceHash,colliderHash,bytes}]}`. Type6 entry `{kind:6,schema:2,sourceHash,meshHash,bytes,source:{kind:4,schema:2,bytes},near:true}`. Source type4 only is not renderable without producer mesh. A07 still owns collision completeness.
Primary terrain atlas: `scope:"terrain-v1",sourceHashes:[],terrainWorldId,provenanceSha256` plus normal atlas byte digests/world key. DEV must mark canonicalWorld:false. Up to seven additional building material pages with exact plan sourceHashes; each active building maps exactly once. WebGL2 uploads, binds per range and reads back every page. 8 pages total per set; split residency windows explicitly, never silent trim. A06 must supply actual scope receipts, no inferred bindings from old city profiles.
Natural-only scene valid, planHashes:[]; no fake building hash. For DEV prepared transaction `expectedCatalog` and `expectedNearCatalog` both mandatory, catalog identity `{domain:"DEV-CITY-v1",canonicalWorld:false,contextId,terrainWorldId,planHashes,tileHashes}`; `near:false` excludes far visual ranges from near catalog and permits planar terrain LOD. Existing C1 single-plan shape unchanged. `nearBatches` are actual readback ranges, not independently verified coverage; A10/A07 must check against independent producer streams and stage physics before sync commit. DEV and multipage WebGPU explicitly unsupported; old WebGPU remains unchanged.

### Actual A05 split meshes and road surfaces
Actual A05 artifact 15591599822 emits exterior and interior type6 records for the same plan/chunk. DEV uniqueness is independent meshHash; audit retains chunk and part. A10 supplies both parts for complete near sources, exterior only for far. A02 never silently drops required ranges. Increased material budget to 32 pairs per active set (13,317,120 raw texture bytes; maximum two sets 26,634,240 bytes plus 16MB vertex buffers; excludes driver/JS overhead). This is a bounded implementation choice for real city density, pending A00/A10 profiling; 64 range and 8MB vertex cap unchanged. Render-only A03 road receipt `roadSurface:{contextId,sourceWorldId,sha256,bytes}` is separate from all C1/DEV record types. Exact original JSON SHA256, active source tile hashes, triangle cell and barycentric integer heights/winding checked; group by terrain tile, asphalt material, polygon offset to avoid coplanar depth fighting without terrain edits. Road ranges included in actual GPU readback, not in collision catalog. No trunk/rail overlapping mesh until A03 union/transport receipt reviewed.

DEV-only active set budget revised after actual A05 density measurement: 96 ranges, 12,000,000 expanded vertex bytes and 12,000,000 source bytes total, per-record WASM cap stays 8,000,000. C1 unchanged at 64/8MB. Full actual 3x3 largest near geometry before terrain/roads 11,600,064 bytes; old 8MB cannot cover it. With 32 page pairs max one active set uses 25,317,120 raw GPU payload bytes, two sets <=50,634,240 bytes (not measured process/device memory). Reject oversize rather than trimming physical coverage. Actual window audit required; A10 chooses near and far based on safe physical coverage.
## Independent city horizon (A02 #38)
Opt-in `cityHorizon:true` on DEV WebGL2 renderer extends Rust projection to 750m while preserving near clip and 004 camera. `createHorizonStream(renderer,provider)` receives exact immutable A01 terrain and A05 exterior assets from A10 (not a new generator). Horizon residency and audit are independent from `prepareScene/commitScene/abortScene`; near/physics catalog remains exactly unchanged. Render-only LOD1 is source-provided exterior partition, no interior/solid proxy and no decimated/fabricated facade. Each exterior is checked against independent A05 expanded-stream SHA256/count/origin/material histogram after actual GL readback. Far terrain uses exact natural tiles and planar-only LOD, roads use existing A03 source receipt. Same range drawn only once when promoted to near. Conservative frustum culling across both layers; separate visual texture refcounts, content-addressed shared terrain page, single pending upload, stale cancellation and explicit errors. Hard 240-resource / 40,000,000-byte visual GPU payload cap in addition to prior bounded near sets. No claim of full process memory, hardware throughput or exterior triangle decimation.

Visual window center uses 15m hysteresis, independently of A10's physical 12m margin. This specifically fixes observed centimeter drift at the exact spawn chunk boundary (Chromium previously loaded a different 13-tile column). Actual camera still follows A07 every frame; no pose quantization. New browser regression physically walks west then east from the actual spawn, audits the evicted/reloaded horizon and exact near catalog after both transitions.

Observed Chromium route stall while initial 202-resource horizon was actively uploading (run 46889693642/job 143490368111, 53cm overshoot, tick 2978, no recovery/drop). Fix: prepare initial bounded visual window in existing loading menu while renderer/physics are paused, before accepting gameplay; subsequent visual updates yield 24ms between uploads while playing. Use WebGL2 nonblocking fence polling before readback, verify each actual immutable texture object once per upload (shared terrain page readPixels proof cached only for that same object), and re-read actual unique textures in explicit full visual GPU audit. Every exterior vertex range still independently compared, all original route thresholds unchanged. Cold-start cost is a tradeoff to measure, not a hardware performance claim.
