# AGD5 exact source-bound single dynamic door

Separate fixed-context successor. Preserves AGC4 and HCL1. Authorizes exactly the original `00A-entry` door in the proven stepped slab (stable door ID `55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce`). Other physical leaves remain open at original approved poses. No general door engine, GPU change, mesh interpolation or opening animation. The observable switch is atomic between authored geometry and colliders; physical movement cannot advance during accepted, unsealed door actions.

## Source semantics

The initial full near packet is byte-for-byte the AGC4 format except ASCII magic `AGD5`. It carries original exact 37-site development context and index, source C1 and closed parcel roster per actual window, and original typed interior JSON when the original tower belongs to the roster. Its existing state field is 1 open or 2 closed. Once active, a near packet must match the last sealed state as read by 16; it cannot change the door. East keeps state identity even though its rendered overlay count is 0. All AGC4 original support, overlap and resource gates retain their limits.

The mid window is the only window with the exact selectable leaf and both prevalidated worlds; whole-portal canonical SHA-256 `25b70138bb285ab5809badf4933cb622ddfe83d2e808b562a2b93d6fb1347020`. No caller can offer substitute leaf, hinge, useful distance, player location or actor bounds. Both authored endpoint prisms bind to the same overlay as exact and cannot overlap any remaining physical solid. The exact gate independently bounds quarter-turn geometry:
- The source actor envelope is the full authenticated conservative rectangle extruded using exact leaf Y; A07's current body must clear it and both original endpoint worlds, still meet grounded support and be within 1.45 m of the authored interaction anchor and 0.18 m of its floor.
- For actual wall clearance, the rectangle's outward/negative-Z corner is excluded only from the geometric leaf sweep, not from actor protection. In hinge-centered coordinates, closed points have z≥0; during the quarter-turn toward negative X any rotated x>0 necessarily has rotated z≥0. Exact squared radial extremum bounds plus ordered authored endpoints certify two enclosing rectangular wings in source units. Every other full scene prism is checked against both wings. The actual doorway jamb touches the split boundary but has no positive volume intersection. Even if near walls or other leaves changed, admission fails closed rather than skipping an obstacle.

## ABI and transactions

Exports `a07_dynamic_{reserve,prepare,validate,commit,abort,rollback,seal,advance,read}` retain usual near-set semantics (bounded movement while active; no motion during provisional past commit). Max near packet 4 MiB. Door intent uses one separate export, `a07_dynamic_door_prepare(revision:u32, nonce:u32, desired:u32)`: exact 00A only, 1 open, 2 closed. Zero means accepted/now motion-paused. Denials 1 busy/absent, 2 reach/grounded/elevation, 3 occupied exact pose/sweep, 4 stale revision/nonce, 5 invalid or no-op state. `a07_dynamic_door_error()` repeats last intent result without changing sealed state. Accepted prepare consumes revision and nonce monotonically, even after abort/rollback.

Read 0..13 retain AGC4 conventions. 14 sealed door nonce (0 initially), 15 whether actual selectable leaf is active, 16 sealed state regardless of tower visibility, 17 read-only eligibility (0 absent or busy, 1 eligible, 2 out of reach/grounded/elevation, 3 occupied). Fields 0..16 never expose candidate before seal. Desired GPU endpoint is an immutably selected source record by accepted intent, not a mesh from the caller. Application holds old GPU packet until actual matched readback and successful paired publication, restores both on failure, forwards no elapsed motion during the paused action, and does not claim a continuously moving/rendered leaf.

```sh
P=experiments/agent-07/integration/dynamic-runtime-v1
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-dynamic-runtime.mjs" WASM dev-terrain.json EXACT-ENSEMBLE-INDEX.json PARCELS_DIR EXACT-APARTMENTS.json
```

All bytes from the exact AGC4 source and recipe. The verifier retains old near/rollback, full 8-storey stair, civic and fixed open/closed regression controls and exercises an actual dynamic close and open from source ground through the original 00A doorway, with occupied, unreachable, stale and forged bypass negatives. Candidate compiled source `297bda0c0cfc8346cb024aaa08a17ceb5cb80c49`.
