# AGS1 local DEV pilot

The isolated WASM target runs the existing A07 feet-anchored world-box controller in a bounded window. It consumes original type-10 terrain bytes and raw A00 rational building records. It is not the frozen 004, an A05 admission, regional streaming, a full-world simulation, or a deployable network protocol.

## Exact binary packet

All numeric fields below are little endian and tightly packed. The entire packet must end after the last parcel. Records may be reordered; their source identities and closure are independent of order.

1. Four bytes ASCII `AGS1`.
2. Thirty-two planning-context bytes `93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0`.
3. Positive `u32` monotonically increasing stage revision, starting at 1.
4. Three `i64` spawn anchor X/Y/Z centimetres: `[-101250,76800,48750]`.
5. One length-prefixed byte record (`u32` length 160 + original C1 manifest bytes).
6. `u32` terrain count 8, followed by 8 length-prefixed byte records, each `u32` length 1057 + original C1 TerrainTile bytes from the separately verified development carrier. The carrier source WorldId `c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f` is separate from the planning context.
7. `u32` parcel count 2, followed by 2 length-prefixed byte records, each `u32` length + exact compact raw A00 parcel JSON, not JS re-serialization and not outer package JSON.

WASM independently verifies each original hash, canonical decoding and complete matched identities. It checks adjacent height seams, exact convex rational shapes, strict solid overlap (boundary touch is allowed), finite window containment, bounded spawn and current player support. The local terrain uses the true C1 top triangulation, rendered-side parity must still be checked independently. The intended corridor is only a waypoint source; this packet does not add engineered road geometry or certify an approach/interior.

## Controls

- `memory`, `a07_successor_reserve(size:u32)->ptr` (0 invalid). Copy exact packet to that WASM memory offset, then `a07_successor_prepare()->u32` consumes it. No movement or activation.
- `a07_successor_validate(revision:u32)->u32`, `a07_successor_commit(revision:u32)->u32`, `a07_successor_abort(revision:u32)->u32`: mismatch is failure. Preparation/validation/commit cannot move the player. A valid aborted revision is not reusable.
- Commit retains the previous stage. Before GPU pairing succeeds call `a07_successor_rollback(revision:u32)->u32` on any edit failure; after success call `a07_successor_seal(revision:u32)->u32`. Unsealed stage is hidden from reads and movement is rejected. Before the first seal read(8) is 0. No async gaps may expose the rendered provisional stage.
- `a07_successor_advance(elapsed_ns:u64,x:f64,z:f64,flags:u32)->u32`: JS passes a BigInt for elapsed; already world-axis desired motion, each axis limited to [-1,1]. Bits 1 sprint, 2 crouch, 4 jump, 8 unfocused. Existing native 60 Hz simulation. At the finite coverage edge, an advance that would cross the player margin or recover is rejected without pose mutation; read(7) marks blockage. This is not streaming.
- All status functions use 0 for success, 1 for invalid/rejected. `a07_successor_read(field:u32)->f64`: 0/1/2 feet XYZ metres relative to frame [0,0,0], i.e. world metres; 3 grounded (0/1), 4 revision, 5 ticks, 6 recoveries, 7 edge blocked, 8 committed active (0/1). Other fields or absent pose are NaN.

## Actual-input repro

```sh
cargo +1.85.1 test --locked --manifest-path experiments/agent-07/integration/successor-admission/Cargo.toml
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path experiments/agent-07/integration/successor-admission/Cargo.toml
node experiments/agent-07/integration/successor-admission/test-pilot.mjs WASM DEV-TERRAIN.json RAW-HOUSING.json RAW-WORKSHOP.json
```

See the companion README for independently reproducible raw parcel pins. Carrier archive is produced by A00 `export_dev_terrain_c1.py ZIP -11 4 -8 5`, content digest `b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896`. No release claim from Node WASM alone; browser/renderer pairing and actual walk remain separate evidence.
