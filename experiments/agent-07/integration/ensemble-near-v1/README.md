# AGC3 actual revised ensemble near-window physics

A separate development stage consuming City ensemble `76734aac37c87b6f3a56d96c907fbb581a3850a9e26055889c32750d5e2638c6` and independently pinned source index `188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3` (City revision `3dd337c661b27ab1affb9e6b0f301fdf7c8be9d4`). AGC2, AGS1, 004, original controller, and previous single-building proofs are unchanged. This is not a new official WorldId, an A05 admission or a public release.

Full exact record closure excludes all unpinned bytes. Separate compact/elongated, heavy housing, and unchanged civic access digest domains are verified; null legacy flags never confer authority. Rational solids remain exact until local conversion, with proper convex collision planes. For explicitly terrain-bearing piers and frontage/side stair treads, independent support samples use original type-10 C1 triangle heights at each footprint corner and centre and a 2 cm carrier quantization tolerance. Strict volumetric overlaps between actual covered prisms are rejected; boundary contact is allowed. Neighbouring source terrain must be supplied even if only a foundation footprint needs it outside the active rectangle. This does not certify structural engineering or fully traversable untested floors.

| West tile X | Active X m | Required exact tiles | Required exact parcels | Effective prisms |
| --- | --- | ---: | ---: | ---: |
| -11 | [-1100,-970] | 4 | 23 | 3084 |
| -10 | [-1000,-880] | 5 | 22 | 3124 |
| -9 | [-900,-700] | 5 | 4 | 500 |

Z is [400,600] m in each, inset 0.35 m on all sides during movement. The immutable source window is required tile closure: rectangular 2×2 source indices union `required_closed_terrain_chunks` for every independently selected parcel. Source parcel selection uses inclusive intersection of its rational XZ bounding extent with the active rectangle. Every exact original parcel is fetched whole; only its complete prisms intersecting the physical window are indexed. An AABB is never a narrow-phase collision shape. Cap is 3,600 effective prisms, not all 5,881 produced. Middle needs supplemental [-11,4], east needs [-10,4]. Replacements require active full-body overlap, unchanged route entry ID and identical controller position/tick/contact proof, with provisional state hidden until seal.

## Binary ABI

Little-endian: ASCII `AGC3` (4 bytes); 32-byte planning context; 32-byte ensemble content digest; 32-byte verified index digest; revision u32; west tile x i64; entry u32; one length-prefixed 160-byte original C1 manifest; u32 tile count and length-prefixed exact C1 type-10 records; u32 parcel count and length-prefixed exact source raw parcel JSONs. Length prefixes are u32, order may vary within each collection, exact EOF, no JS re-serialization. C1 source context, planner identity, and ensemble digest are separate. Packet cap 4 MiB, each raw parcel ≤512 KiB.

Initial spawn selection only: entry 0 from west, core ground anchor XYZ m [-1012.5,768,487.5]; entry 1 from middle before tower, [-962.5,765.34,453.4044]; entry 2 from east before civic frontage, [-885.0912294077713,764.34,439.9087705922287]. Grounded placement resolved by original terrain and normal bounded controller spawn. No respawn, hard local shortcut or mid-session switching. Revisions and reserve/prepare/validate/commit/abort/rollback/seal/advance/read have AGS1 semantics, separately prefixed `a07_ensemble_*`. Read fields 9=west, 10=active prisms, 11=entry. Frame [0,0,0], feet are world metres. Keep visual stage provisional until the exact matching physics state seals. `advance` only uses given world-axis motion; it cannot switch windows or teleport.

## Reproduce exact tests

```sh
cargo +1.85.1 test --locked --manifest-path experiments/agent-07/integration/ensemble-near-v1/Cargo.toml
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path experiments/agent-07/integration/ensemble-near-v1/Cargo.toml
node experiments/agent-07/integration/ensemble-near-v1/test-ensemble.mjs WASM DEV-TERRAIN.json ENSEMBLE-INDEX.json PARCELS-DIR PACKETS-DIR
cargo +1.85.1 run --locked --release --example verify-ensemble --manifest-path experiments/agent-07/integration/ensemble-near-v1/Cargo.toml -- PACKETS-DIR PARCELS-DIR
```

Generate each `PARCELS-DIR/<id>.json` using City `export_dev_heavy_ensemble.py` from actual #47 ZIP 15641783493, verified native assignments, and original 954d2031 cohort index: `canonical(build_ensemble(...).forms[id].draft)` (no trailing newline). Independently compare new index and exact source digests, including type-10 original development carrier. The optional test packet directory contains the exact original AGC3 uploads core-west/replacement-middle, tower-middle and civic-east.

## Verified actual WASM result

Pinned Rust 1.85.1 production code `fdcf2ba88b188d889942452cdcfa5e5aef3d0d74`; local measured WASM SHA-256 `0e749d7c5aaa20ffb877ae54d2694f8c713695331cd4d045c0ef76537cc4b5c1` (not a cross-machine common-path digest). Data regenerated independently, complete 37-site source. Core walked and atomically swapped from 3,084 to 3,124 active prisms across 460 ticks, exact pose and rollback, six rejected invalid inputs. Within full neighbouring geometry, the heavy route still walked 90.3198 m / 2,671 ticks / 158 checkpoints, and the civic route 29.1643 m / 862 ticks / 19 points, zero recoveries. These are Node/WASM physics receipts, not an accepted browser/GPU package or public ensemble.

## Independent native and remapped-WASM results

The separate native verifier (`c60e5156c5ed0b1a9d7a64decd62a916abe4c107`) passed the same four source packets. Core matched WASM end positions and effective counts across 460 ticks (native revision 2 instead of 3 because its test skips the extra rollback cycle). Heavy 90.3198451 m / 2,671 ticks / 158 waypoints and civic 29.1643333 m / 862 ticks / 19 waypoints matched exactly. An independently path-remapped WASM build (SHA-256 `cea3e50132b34d8527b22ad3e45a7901b6c130a3030670c2f116e9b303553c81`) also passed full original-byte tests. Packaging and browser/renderer verification remain separate.
