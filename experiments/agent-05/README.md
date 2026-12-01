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
