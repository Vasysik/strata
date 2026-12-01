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
- experiments/agent-05/s1/from_a04.py

The diagnostic SVG/HTML viewer and OBJ conversion do not create authoritative geometry. Root A01 toolchain, schema, shared codecs and upstream A03/A04 semantic inputs are owned by their producers and included separately. A01 verifies actual bytes before manifest creation; A05 verifies manifest/generator/params digests and actual same-world records. Do not identify two semantic revisions as the same WorldId.

Parameter values to register in A00/A01's shared sorted S1 parameter document (proposed keys, not independent manifest): a05.panel.sections=1; a05.panel.width_cm=1400; a05.panel.depth_cm=1200; a05.panel.floor_cm=270; a05.panel.floors=9; a05.panel.wall_cm=10; a05.panel.stair_riser_cm=15; a05.panel.stair_run_cm=28; a05.panel.stair_width_cm=125; a05.panel.bath_width_cm=180; a05.panel.approach_cm=400. One historical A04 parcel with usable approach, exact canonical ID and lineage. No typology registry extension, no terrain generation in A05. Fixed numbers in generator source also committed; A01/A00 must review parameter-key names and ensure consistency before freeze.

Slot: section+1:8 | floor+2:8 | side:8 | role:8 | semantic subslot A:16 | semantic subslot B:16. Zero absent; side 1 left, 2 right. Roles in crates/strata-architecture/src/slots.rs, no alias fallback. Wall segment subslots are offset centimeters in semantic wall and elevation; stairs use numbered risers; portal slot = ordered from/to endpoint high32 tuples (each unique room/approach role, reverse traversal same portal). Building/collider slot 0, parent and stage identify them. Registry immutable within committed world; generator changes require new manifest revision.

Iteration 4: A00-allocated production crate now owns the canonical projection and numeric registry. The original, unchanged local panel grammar is linked once via path dependency; the S1 CLI calls strata_architecture::project and does not contain another implementation. Include both real source paths in reviewed closure. A01/A11 stage workspace membership and regenerate root lock in disposable assembled tree; A05 never edits root. Terrain mesh spans identify the shared A01 ChunkId, not TerrainTile source hash. Actual source hash remains the canonical type-10 record digest.
