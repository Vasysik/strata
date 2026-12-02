# AGC2 near-window admission

Isolated A07 development target for the exact 37-site A00 cluster `7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119`, not a replacement for pilot AGS1, frozen 004 or a new WorldId. No old crate files or byte formats are changed. This does not certify canonical A05 buildings, constructed circulation, browser/GPU pairing or public release.

## Trusted inputs and window closure

Build pins the exact 13,926-byte source index from A00 `d8a0a3bf3d5c954d33151a92718e32323773a15d`, SHA-256 `954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da`. Every entry must match actual exact parcel bytes SHA, decision, purpose, prism count and rational XZ extent. Index was independently regenerated from #47 artifact 15641783493 and native lot assignments. C1 carrier manifest and 8 source tiles remain the separately pinned local development context and are never conflated with planning or 004.

Each window accepts only its exact rectangular 2×2 source terrain closure. Active collision rectangles below are smaller than or equal to that terrain closure. Z is [400,600] m in each, with 0.35 m inset in both axes for actual body movement.

| Window west tile | Active X m | Required exact parcels | Maximum input prisms by selected parcel sum |
| --- | --- | ---: | ---: |
| -11 | [-1100,-970] | 23 | 3423 |
| -10 | [-1000,-880] | 22 | 3280 |
| -9 | [-900,-700] | 4 | 492 |

Parcel closure is intersection of closed rational XZ extent with the active rectangle (1 m = 100,000,000 numerator units). Always supply the entire original matching parcel JSON, then the native solver filters only certified complete prisms whose AABB intersects active coverage. AABBs are only used to conservatively select admitted primitives and to accelerate broad phase, not to replace oriented collision. The active set caps effective geometry at 3,600 prisms; original cluster has 5,759, never all loaded into one movement world. Qualify actual counts and measurement separately from the table's input upper bounds. Strict positive-volume overlap is rejected, boundary contact allowed. All timestamps, terrain edges and world source receipts remain pinned.

Existing player may transfer only when fully inside both old and new bounded windows; stage validation rechecks pose clearance and current grounded contact material. Revision, rollback and visibility are the same semantics as local AGS1, but any new commit is provisional until the paired renderer transaction seals it. Windows are prepared on explicit boundary scheduling, not refreshed on every movement.

## Binary ABI

All integers are little endian. Packet is: ASCII `AGC2` (4 bytes); planning context (32 raw bytes); cluster content hash (32); certified index SHA-256 (32); revision u32; western tile coordinate i64; one length-prefixed original 160-byte terrain manifest; terrain count u32=4 and length-prefixed original 1,057-byte C1 type-10 records; parcel count u32 and length-prefixed original raw parcel JSONs for the exact closed window. Prefix length u32. EOF required. Inputs may reorder within each list. Spawn fixed to XYZ cm [-101250,76800,48750], frame [0,0,0].

`a07_cluster_*` symbols are isolated from `a07_successor_*`; reserve/write/prepare/validate/commit/abort/rollback/seal/advance/read otherwise use AGS1 signatures. Extra read field 9 returns western tile X and 10 the active prism count. Pose output world metres, absent/unsealed state hidden. Verified C1 seam, exact support and 60 Hz Controller are inside the physics window; external renderer independently authenticates its same-set projection.

## Reproduce

```sh
cargo +1.85.1 test --locked --manifest-path experiments/agent-07/integration/cluster-near-v2/Cargo.toml
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path experiments/agent-07/integration/cluster-near-v2/Cargo.toml
node experiments/agent-07/integration/cluster-near-v2/test-cluster.mjs PATH_TO_WASM DEV-TERRAIN.json CERTIFIED-INDEX.json PARCELS-DIR
```

Generate `PARCELS-DIR/<parcel_id>.json` from each independently regenerated original block building via A00 `canonical(building)`, no newline. Test uses actual source route heading through the western/central overlap and exact WASM byte transfers; no browser conclusion.

## Verified actual-source result

Rust 1.85.1 native build and wasm32 build passed on code at `6436ed5973a204a155e025a4fa91ab15a60833ba`. Local WASM SHA-256 `d81ccd7c2674daa7176e4ae775a4f16f6f4e1a9f69ada999d7e8e6b461551853` (this identifies the observed build, not a path-remapped cross-machine golden). Node actual-byte test admitted 3,103 west prisms, moved from X -1012.5 m to -996.64167 m, atomically replaced with 3,020 middle prisms preserving exact player state, then continued to X -986.4477 m after 460 ticks. Six malformed/unadmitted cases and rollback were rejected/preserved as expected, zero recoveries. Independent producer replay predicts 469 effective east prisms; east physical movement was not exercised. This is native/Node actual WASM evidence, not a browser or full-route acceptance.
