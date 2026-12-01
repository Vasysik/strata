# STRATA A05: panel housing vertical slice (experimental)

Issue #4; partial P4-01/02/04/08/09/10/11/12/19. Base 02e31188172d7fb1af539fd6bc54946d884bf319. Nothing in the production backlog is accepted or closed. All data is original procedural geometry; no external assets, no dependencies.

## Run
From repository root:
```sh
cargo test --locked --manifest-path experiments/agent-05/Cargo.toml
cargo run --locked --manifest-path experiments/agent-05/Cargo.toml -- /tmp/strata-a05
```
Open /tmp/strata-a05/parcel-101/floor-0.svg, floor-1.svg, floor-8.svg, floor--1.svg, floor-9.svg and route-elevation.svg in a browser. Repeat for parcels 102 and 103. building.obj is the actual generated triangle mesh (meters, Y up); colliders.csv and route.csv use integer local cm (x,y horizontal, z up). portals.csv links semantic nodes and openings. terrain-terrace.svg is a separate grade fixture. No committed screenshots or fabricated output.

## Model
Three explicitly synthetic A04 parcel fixtures (one, two, three sections; bay widths 12/14/16 m); 12 m depth, nine occupied floors at 2.7 m pitch, basement and roof. Two two-room apartments per section/floor, central corridor, two-flight 18-riser stairs, balcony slabs/guards and open window/door holes. Each floor has its own wall segments and floor slabs, excluding stair shafts. Basement storage/service, roof access and separate stepped-grade footing fixture. Door holes are cut into the same walls used for mesh and collider; graph records their IDs. Open windows have no glass. A staircase edge contains ordered foot-level tread/landing waypoints; BFS links entry, all intended rooms, balconies, basement and roof. This is a geometric route, not a claim that the A07 capsule can already walk it.

BuildingPlan, MeshBatch, Collider are experimental Rust structures, NOT the agreed production API. IDs are local fixture parcel/section/floor/role strings, not A01 canonical world IDs. Geometry uses bounded integer centimeters; OBJ float conversion is render-only. No RNG needed for the bounded typology grammar. Terrace strips meet below the basement slab; they are not yet a full engineered terrain cut/fill or accessible entrance grading system.

## Verification and limitations
Five test functions cover deterministic generation, 28 parameter cases, graph reachability, blocked openings, invalid inputs, mesh/collider correspondence, tread rise/run and sampled headroom, footing continuity. Validation checks room overlaps and portal waypoints, not continuous capsule sweeps. Room/portal geometry is simplified: no separate bathroom/kitchen, utility shafts, lift or structural calculations; railings are solid collision guards, stair railings and all engineering support/load checks remain incomplete. No actual player controller, no WASM renderer integration, no physics certification, no real parcel or terrain input. Wall joints are geometric segments rather than an authored material atlas. Roof/balcony geometry and tread clearance need A07 review. No proof of continuous navigation or render performance.

Local runtime has no cargo/rustc and cannot resolve github.com; GitHub writes via connector work. No Rust execution or SVG/OBJ artifact generation observed in this run. Cargo.lock is dependency-free and hand-authored pending Cargo verification. A11 should run native test, fmt, clippy, WASM library build and export command; publish actual artifacts. Formatting may need rustfmt. Draft until tested and contracts reviewed.

## Integration and rollback
A01: replace fixture IDs with canonical IDs and checked world-to-local cm.
A03/A04: use terrain query and historical parcels, not synthetic fixtures.
A02/A07: review indexed mesh and collider exports, then test capsule route and stair headroom.
A06: replace placeholder material tags with approved material taxonomy.
A00: approve interfaces before moving into strata-architecture and strata-interiors.
A11: CI, artifacts and browser/capsule checks after engine integration.

Rollback: discard this isolated branch/PR; no changes to main, existing prototype, dependencies, world identity or services. Next: compile and fix CI, add apartment subdivisions and shaft/guard validation, continuous navigation and terrain adapter before production migration.

## Iteration 2 — CI fixes, functional interiors, C1 S1 assembly
Previous immutable CI: https://github.com/Vasysik/strata/actions/runs/46730327371/job/142939595462 . Native and WASM build and export succeeded; tests failed on `<- ` syntax (negative comparison), Clippy reported too many wall arguments, formatting differed, Playwright screenshot timed out. Actual generated OBJ/SVG/CSV evidence: https://github.com/Vasysik/strata/actions/runs/46730327371/artifacts/15533761128 . These are **old SHA** artifacts, not second iteration evidence.

Applied the CI rustfmt diff and corrected the comparison. Wall plane tuple reduces function arguments. Each apartment now includes living room, kitchen, bath and separate bedroom, using real wall/door partitions. Added a test for counts/reachability of all four room functions. Exported SVG now has explicit dimensions and a static HTML atlas using relative file paths; open `out/index.html`. This is a floor-plan diagnostic, not interactive 3D gameplay. A11 should capture the HTML page via local HTTP and a bounded viewport; prior screenshot timeout occurred in A11's Playwright full-page SVG capture, not in Rust export.

S1 assembly lives in `s1/` (separate workspace, requires staged A01 #14, A02 #16, A04 #13, A07 #20 plus A03 #17 through A04; not part of standalone test). It calls A01 core/world functions for manifest decoding, ObjectId, domain hash and bounds; consumes actual A04 JSON parcel and terrain sample. Strict world/parcel/history/grade validation, all four centered entrance orientations, checked C1 x east/y up/z south, material 1/4 and role registry, sorted 32-byte IDs, canonical type-4 candidate byte record and common plan hash. Semantic slot proposal: LE first eight bytes of A01 domain hash STRATA/a05-slot/C1 of semantic label; reject duplicate IDs, request A00 review. S1 does not register unapproved typologies. Parcel snapshot natural sample is from A04's A03-derived data, not a new terrain generator. Positive-grade approach support is included; full basement excavation, road/grade continuity and actual A03 layer 1 tile remain missing. No actual terrain physics included.

A02-owned solids_mesh and to_gpu called after clipping semantic solids to each C1 100m chunk, preserving source component IDs; interior clipping caps may duplicate coplanar internal faces. Output `mesh-batches.csv`, f32le streams, `mesh-source.csv`, `building.c1`, `colliders-c1.csv`, metadata. Actual A07 C1 world/Controller used for route from outside to ninth floor, exports tick trace and fails on a stuck waypoint or wrong final elevation. This is a test harness, NOT a reported successful traversal. A02 browser currently only accepts its own WASM buffers/free camera, not external A07 pose; browser hookup requires A02/A10 shared hooks. No new renderer/controller implemented.

On a staged checkout with all listed dependencies, run:
```sh
cargo +stable test --locked --manifest-path experiments/agent-05/Cargo.toml
cargo +stable fmt --manifest-path experiments/agent-05/Cargo.toml -- --check
cargo +stable clippy --locked --manifest-path experiments/agent-05/Cargo.toml --all-targets -- -D warnings
cargo +stable run --locked --manifest-path experiments/agent-05/Cargo.toml -- /tmp/a05
cargo +stable check --locked --manifest-path experiments/agent-05/s1/Cargo.toml
python3 experiments/agent-05/s1/from_a04.py /tmp/a04-s1.json --manifest /tmp/a04-manifest.bin --out /tmp/a05-s1
```
The exact 160-byte A04 manifest must accompany JSON (or manifest hex field); reject mismatch rather than invent a genesis. S1 lock candidate derived from A01 registry lock, not verified by Cargo yet. A02 uses APIs newer than 1.85.1, so stable toolchain required until A01/A02/A00 agree on MSRV; do not change root toolchain. All new code remains uncompiled locally. A11 must run isolated tests and assembled S1 on immutable heads and publish real outputs. P4 acceptance remains open. Next: fix new CI findings, prove A07 stairs and browser route, supply engineered terrain excavation, then expand registry via A00.

## Iteration 3 — one real historical S1 building, no fixture substitution
The exact 451bf69 baseline CI passed; the later isolated snapshot 65f2e60 has six passing native tests, native/WASM build, actual OBJ/SVG and browser capture, but Rust 1.85.1 Clippy comparison_chain failed. Log https://github.com/Vasysik/strata/actions/runs/46737609755/job/142965652744 and artifact https://github.com/Vasysik/strata/actions/runs/46737609755/artifacts/15535883528 . The comparison is now a match; rerun required. Old staged S1 compiled but failed upstream history viability. Do not equate any previous snapshot with this new code.

### Actual S1 inputs and reproducible commands
A00/A11 assemble immutable subject commits from this repo. A01 provides manifest.bin, S1-GENERATOR-v1.txt, S1-PARAMS-v1.txt; use its source-list verifier before running all producers. A04 output directory must contain history.json, handoff.json, records.json, selected-parcel.bin, history region record, grade bodies, terrain records, exact manifest. A03 full-region artifact must contain the same manifest.bin, west/east-0/1.bin and matching CSV indexes (actual 1600 C1 tiles each). No flat terrain, regenerated parcel, synthetic road or private manifest fallback.
```sh
cargo +1.85.1 test --locked --manifest-path experiments/agent-05/Cargo.toml
cargo +1.85.1 fmt --manifest-path experiments/agent-05/Cargo.toml -- --check
cargo +1.85.1 clippy --locked --manifest-path experiments/agent-05/Cargo.toml --all-targets -- -D warnings
cargo +1.85.1 run --locked --manifest-path experiments/agent-05/Cargo.toml -- /tmp/a05-fixture
# staged checkout with A01 root, A02/A03/A04/A07 approved heads
cargo +1.85.1 test --locked --manifest-path experiments/agent-05/s1/Cargo.toml
cargo +1.85.1 fmt --manifest-path experiments/agent-05/s1/Cargo.toml -- --check
cargo +1.85.1 clippy --locked --manifest-path experiments/agent-05/s1/Cargo.toml --all-targets -- -D warnings
python3 experiments/agent-05/s1/from_a04.py /tmp/a04 --manifest-dir /tmp/s1-manifest --terrain /tmp/a03 --out /tmp/a05-s1
```
The new command supersedes iteration 2's positional hexadecimal interface. It stages only real A03 tiles covering actual A04 road/parcel and 30cm radius, checks byte-identical parcel tiles from A04, validates all canonical records with A01 codecs, grade body hashes, lineage, triangle/grade samples, exact seam heights and route coverage. A01's common BuildingPlan/Collider/MeshBatch/Portal codecs perform roundtrip validation; source hash from the single immutable BuildingPlan. A02 clip_solids removes artificial chunk-cut faces. All records from the actual plan, not a second generator. C1 terrain span uses tile record hash pending A00 confirmation.

A07 SceneInput consumes all actual engineered tiles and the source catalog from validated A02 CPU mesh adapter. No single-tile or building-only fallback. Native gate walks street -> entry -> stairs to floor 1 -> apartment -> return, then roof and basement round trips. One controller, real fixed ticks, zero recovery required, displacement and strict checkpoint checks; preserves trace/failure. Terrain still needs a legitimate basement excavation contract: no fake excavation. Route must fail if actual surface blocks entry/stairs/basement. No new building typologies.
 
### Browser artifacts
`building.c1`, `colliders.c1pack`, `portals.c1pack`, canonical MeshBatch records, `mesh-batches.csv`, `terrain-tiles.csv`, `physics-scene.json`, `route.json` (base, phase names per A07), `route-extra.json`, `route-plan.csv`, `a07-trace.csv` (only when physical simulation actually starts), `route-status.txt`, `s1-status.txt`, `building.obj` from actual A02 batches, `floor--1.svg` through `floor-9.svg` from actual plan, `index.html` diagnostic viewer. Metadata and CSV retained for A06 join. `renderer-sources-native.json` is only validated native A02 adapter catalog, NOT evidence of actual GPU upload. Browser A02/A10 must report their own actual uploaded plan/tile hashes and use exact same tile set as `terrain-tiles.csv`, then load A07 scene, camera from actual controller, no free-fly acceptance. A07 existing Node route runner accepts WASM + physics-scene.json + renderer source catalog + route.json. Browser live play and physical route pass unverified. Viewer is static, relative paths only; publish only reviewed CI-generated artifacts. No direct deploy.
 
A00 approved numeric slot layout at 65f2e60: section+1, floor+2, side, role, subslot A, B; building/collider zero; portal tuple of ordered endpoint slots, reverse traversal same ID. Registry in s1/src/slots.rs plus generated-role uniqueness tests. Actual input source closure/parameters listed in s1/SEMANTICS.md. No hash of label, no mesh-index ID. Code under A05 scope; no main, workflow or other agent branch writes. Latest S1 code not compiled locally (no Rust toolchain, direct GitHub DNS unavailable). Strict staged CI and real screenshots required; P4 remains open.

## Iteration 4 — integration compiler fix and primary acceptance split
Exact 22240fa isolated CI PASS (six tests, native/WASM/fmt/clippy/export and real browser SVG capture): https://github.com/Vasysik/strata/actions/runs/46739315831/job/142974926494 , artifact https://github.com/Vasysik/strata/actions/runs/46739315831/artifacts/15539330720 . Staged run 46739315832 E0063 fixed by forwarding canonical TerrainTile chunk to A07. A05 exact-head diagnostic a14098e compiled A01/A02/A07/S1, 2 tests and strict Clippy passed, rustfmt differences only; applied actual CI diff. c5de35d exact diagnostic all build/test/fmt/clippy green: https://github.com/Vasysik/strata/actions/runs/46741827724/job/142980776458 . That is compile/slot proof, NOT actual S1 traversal. Latest production-port SHA requires another check.
 
A01 manifest CLI now expects real allocated producer crates. Canonical project + approved slots moved into `crates/strata-architecture` (single implementation; original isolated panel grammar linked as a path dependency). S1 CLI only consumes production projection. A01 owns committed root workspace/lock; temporary A05 PR-only compile diagnostic stages exact A01/A02/A07 source commits and adds architecture membership to disposable checkout, with no deploy/write token. This is supplementary compilation evidence, not a second shared integration workflow. A11 still owns real staged world acceptance. A01 requires generator.txt, params.txt, manifest.bin, not earlier S1-... artifact names. A04 selected IDs must match history/records/handoff. A05 validates actual A03 natural birth anchor against natural tile record and grade/body checks, uses ChunkId as terrain span component and preserves type-10 source hash. No private manifest, alternative site, flat fallback or cut.
 
Primary physical route street-entry-stairs-apartment-return is mandatory. On actual successful return write base-route-status.txt. Roof/basement are attempted subsequently in same continuous controller. Optional FAIL or BLOCKED is written explicitly; exit zero only means primary round trip passed, NOT roof/basement acceptance. If roof fails to return, basement NOT RUN; if actual terrain covers basement feet, report BLOCKED, no geometry/collision holes. s1-status.txt lists distinct outcomes. No recovery accepted on primary. Exact same selected parcel/manifest/plan and engineered tile set passed to A02/A06/A07/A10. A02 actual GPU catalog still required in browser; native catalog not GPU proof. New S1 visuals only after actual data exists. Strict CI on final pinned source set and verified shared manifest required before freeze acceptance, no backlog closure.
