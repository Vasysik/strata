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
