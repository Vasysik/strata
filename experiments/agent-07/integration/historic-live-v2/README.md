# HEN2 fixed historical entrance: live A07 ABI

Isolated use of exact HEN1 08da shell and supported historic interior. Source `19575a5d9e5e89ad9128fec4267da8d7e6097b0c`. No changes to fixed apartment AGC4, dynamic apartment AGD5, basement HCL1 or 004. No animated or dynamic exterior leaf, no broader historical admission. Source porch, foyer, switchback and upper unit remain verified as a real separate fixed-state local mode.

## Wire and synchronization

ASCII `HEN2`, LE u32 positive revision, LE u32 immutable session variant, then five LE u32-length-prefixed blocks: original C1 manifest, original C1 `[-11,5]` west tile, original C1 `[-10,5]` host tile, exact original base JSON, exact 08da overlay JSON. Hard cap 512 KiB. Exact bytes/source and removal gates documented in [HEN1 proof](../historic-entrance-proof-v1/README.md). Variant 1 exterior open; variant 2 sole original outward exterior closed; all other 15 selected modeled leaves open. Each selection is an independent game start; packet updates cannot change it after original stage seal. No competing old internal core deck or synthetic floor.

`a07_hen2_{reserve,prepare,validate,commit,abort,rollback,seal,advance,read}` follow paired ABI. Reserve nonzero pointer only for bounded packet. Prepare consumes bytes. Validate/commit/abort/rollback/seal revision are zero on success. `advance(elapsed_ns:u64,x:f64,z:f64,flags:u32)` is fixed-step, max input frame 250ms, flags 1/2/4/8 sprint/crouch/jump/unfocused. Before first seal no active read or movement. During provisional replacement old read stays intact, movement rejected. Rollback restores old or no state; stale revision remains consumed. Seal reuses unchanged actual pose/support at exact safe body if replacing same geometry. Application must stage and verify matching GPU data using same 125 retained original, 112 additions and 16 just-selected leaf geometries and prepare both; only paired successful seal exposes renderer and enables movement. Never reinsert the two removed original internal core decks.

Position metres X,Y,Z. Actual original spawn feet (-999.9984, 767.9353699999999, 512.49); caller may set camera to face +X, enter porch along original route. API output fields: 0..2 XYZ, 3 grounded, 4 sealed revision, 5 ticks, 6 recoveries, 7 blocked, 8 active, 9 host CX -10, 10 structural/prism total 253, 11 CZ 5, 12 variant, 13 removed original core deck count 2, 14 retained original count 125, 15 selected source leaf count 16, 16 support material (1 original terrain, 2 structure). No active: 8 and 12 are 0; other fields NaN.

## Verified actual shared-controller result

Rust 1.85.1 native build and WASM Node PASS. Independent local binary SHA-256 `0be572d025f2f0d44944c741fd5a4484b274057ffdb0a2f1797e0b6928b6fbd7`.

```sh
P=experiments/agent-07/integration/historic-live-v2
cargo +1.85.1 build --locked --release --manifest-path "$P/Cargo.toml" --target wasm32-unknown-unknown
node "$P/test-hen2.mjs" WASM dev-terrain.json BASE.json HOUSE.json HEN1-NATIVE-RECEIPT.json
```

All 51 open route witnesses match HEN1 physical feet/support/tick values; 1,088 fixed ticks, zero recovery, independent positive route from real source street to upper apartment threshold. On the actual stair, revision 3 provisional exposes only previous data and rejects input, rolls back preserving every observable field, rejects stale rev3, then revision 4 seals without altering physical pose/support. Existing controller finishes same route. Closed exterior remains on the same 22 witnessed prefix checkpoints then grounded physical stop at tick 298, 0.3001 m from actual source leaf. Corrupted original inputs, trailing packet, illegal variant, bad initial timing, stale and immutable variant bypass reject. This is live physics ABI, not GPU acceptance or browser test.
