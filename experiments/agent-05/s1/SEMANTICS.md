# A05 S1 semantic input closure

A00 approved numeric slots (PR #24 comment, 65f2e60). A01 owns manifest generation. Add these actual repo-relative bytes to reviewed generator source list, never invent digests:

- experiments/agent-05/Cargo.toml
- experiments/agent-05/Cargo.lock
- experiments/agent-05/src/lib.rs
- experiments/agent-05/s1/Cargo.toml
- experiments/agent-05/s1/Cargo.lock
- experiments/agent-05/s1/src/main.rs
- crates/strata-architecture/Cargo.toml
- crates/strata-architecture/src/lib.rs
- crates/strata-architecture/src/slots.rs
- crates/strata-architecture/src/panel.rs
- experiments/agent-05/s1/from_a04.py

The diagnostic SVG/HTML viewer and OBJ conversion do not create authoritative geometry. Root A01 toolchain, schema, shared codecs and upstream A03/A04 semantic inputs are owned by their producers and included separately. A01 verifies actual bytes before manifest creation; A05 verifies manifest/generator/params digests and actual same-world records. Do not identify two semantic revisions as the same WorldId.

Parameter values to register in A00/A01's shared sorted S1 parameter document (proposed keys, not independent manifest): a05.panel.sections=1; a05.panel.width_cm=1400; a05.panel.depth_cm=1200; a05.panel.floor_cm=270; a05.panel.floors=9; a05.panel.wall_cm=10; a05.panel.stair_riser_cm=15; a05.panel.stair_run_cm=28; a05.panel.stair_width_cm=125; a05.panel.bath_width_cm=180; a05.panel.approach_cm=400. One historical A04 parcel with usable approach, exact canonical ID and lineage. No typology registry extension, no terrain generation in A05. Fixed numbers in generator source also committed; A01/A00 must review parameter-key names and ensure consistency before freeze.

Slot: section+1:8 | floor+2:8 | side:8 | role:8 | semantic subslot A:16 | semantic subslot B:16. Zero absent; side 1 left, 2 right. Roles in crates/strata-architecture/src/slots.rs, no alias fallback. Wall segment subslots are offset centimeters in semantic wall and elevation; stairs use numbered risers; portal slot = ordered from/to endpoint high32 tuples (each unique room/approach role, reverse traversal same portal). Building/collider slot 0, parent and stage identify them. Registry immutable within committed world; generator changes require new manifest revision.

Iteration 4: A00-allocated production crate now owns the canonical projection and numeric registry. The original, unchanged local panel grammar is linked once via path dependency; the S1 CLI calls strata_architecture::project and does not contain another implementation. Include both real source paths in reviewed closure. A01/A11 stage workspace membership and regenerate root lock in disposable assembled tree; A05 never edits root. Terrain mesh spans identify the shared A01 ChunkId, not TerrainTile source hash. Actual source hash remains the canonical type-10 record digest.

## Iteration 5 — final production boundary for A01

The earlier nested-path-dependency fix was validated by run 46746677357: both build/test/clippy gates succeeded when the legacy workspace was explicitly excluded from the temporary root. A00 then directed removal of that dependency altogether after #14 foundation acceptance. The final solution moves the existing grammar verbatim into `crates/strata-architecture/src/panel.rs` (original and moved Git blob cbfd593fc4017411fe4c944b8a2c2e14a8f3238d). The experimental crate retains its own [workspace] and uses a thin #[path] adapter to this one actual source file, matching A03's pattern. The canonical projection uses its own panel module. No alternate grammar and no extra exclude required.

Production inventory:
- crates/strata-architecture/Cargo.toml
- crates/strata-architecture/src/lib.rs
- crates/strata-architecture/src/panel.rs
- crates/strata-architecture/src/slots.rs

Production dependencies: strata-core, strata-math, strata-world (existing A01 workspace declarations). Add only crates/strata-architecture to root members; keep existing excludes unchanged. No production dependency on experiments. For standalone preview and its six tests also stage experiments/agent-05/Cargo.toml, Cargo.lock, src/lib.rs (adapter), src/main.rs, preview.html. For S1 harness also stage experiments/agent-05/s1/Cargo.toml, Cargo.lock, src/main.rs, from_a04.py, viewer.html plus frozen A02/A07 and actual A01 shared sources. All these real files must be available in the staged tree. Semantic inventory above includes actual panel.rs; diagnostics are not a second generator.

A01 owns final root membership and Cargo.lock. Generate root lock with Cargo in the full assembled tree, then cargo metadata --locked and cargo build/test/fmt/clippy --locked as appropriate. Do not copy the architecture-only diagnostic root lock as the full world lock. A05 PR-only diagnostic applies only the new membership locally, never commits root files, and exports actual generated root lock and metadata. No official manifest or real A04 parcel is implied by compiler evidence. Full S1 still requires reviewed source closure, actual role crates, official A01 manifest, and same-world A03/A04 artifacts.
