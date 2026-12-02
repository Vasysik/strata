# ELV2 live East two-section approved-input physics

Isolated successor, adopts only the [exact wider fixed ELS2 source](../east-large-wide-proof-v2/README.md). Does not alter AGW1, facade work, any existing stage, source world, terrain, dimensions or controller. Model remains a planned two-core design; no claim of historical occupancy, applied construction, animation, networking or browser/GPU acceptance.

## Pairing and exact wire

ASCII `ELV2`, then LE u32 **revision, entry, variant**, then exactly four LE u32-length-prefixed original blobs: 160-byte DEV C1 manifest `f026669b…`, immutable 1,057-byte active East [5,3] type-10 `1c03da2486e25d12a3b7733ab18381f4d932e18cf5affbf59c960de6ee76c717`, original City East reserve `d6d6d75896fdf016ba3468e3c12428f25fe709ddfaf66b8225da13efe78f0e83`, full exact wider source `2e0b36e3a85dabed89ccc2b87db5c4982112acbc9759e9b17c59238d227a029a` (1,436,688 bytes, no generator LF). Cap 2 MiB; no geometry fallback. Actual 1,307 admitted physical prisms and uncut same original terrain. Movement within source local world x∈[562.65,599.65]m, z∈[324.00,350.65]m; no other region assembled. A bounded natural verge between both entries is physically traversable by the same body.

Entry 0 western source street feet (573.25,750.54975,329.05)m, entry 1 eastern source street feet (590.75,750.67870,329.05)m, both camera view direction +Z. Variant 0 both exterior open, 1 western exterior solely closed, 2 eastern exterior solely closed. All selected interior leaves retain exact revised authored held-open geometry. Entry/variant immutable after activation; no parameter may change a live door or relocate the actor. To compare fixed fixtures, start independent contexts.

Exports `a07_east_live_{reserve,prepare,validate,commit,abort,rollback,seal,advance,read}`. Reserve yields nonzero original bounded buffer; prepare consumes it. Txn calls zero for success. Grounded old body and original physical support must remain exact on replacement, with no spawn/fallback thereafter. Commit does not show state; movement is forbidden until proper revision seal or rollback. Old revision is still visible through provisional replacement; rollback restores exact prior sealed state or none. Elapsed motion ticks are not compounded while paused; `advance(ns:u64,x:f64,z:f64,flags:u32)` rejects >250ms caller input and invalid components. Flags 1 sprint/2 crouch/4 jump/8 unfocused. Renderer must stage actual same unchanged East terrain, same actual parsed source scene and selected exact original leaf meshes, prove data, retain old frame contents across provisional, and publish only on matching native + GPU seal. No fake alternate mesh or open plane.

Read 0..8: XYZ feet (metres), 3 grounded, 4 sealed revision, 5 physical ticks, 6 recovery count, 7 blocked, 8 active (0 before first seal). Read 9 tile X5, 10 physical prism count 1307, 11 tile Z3, 12 fixed variant, 13 entry, 14 real support material (1 source terrain, 2 exact architecture), 15 western open boolean, 16 eastern open boolean. No active returns NaN except field8=0.

## Actual replay

Compiled `a1ecc41c628da91b6a9082eaae4ebdd79b9cfbc4`, Rust 1.85.1 native compile and live Node WASM PASS. Independent local WASM SHA-256 `2e2753542b68cb31e67e1961862f887af650f0bbc1aa63d59e1eadde009e2bb8`.

```sh
P=experiments/agent-07/integration/east-large-live-v2
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-east-live.mjs" WASM east-terrain.json RESERVE.json EXACT-WIDE.json ELS2-native.json
```

- West and East independent original approaches 55/52 authored upper-room witnesses with full ELS2 native parity. Real west upper end panel stops X581.2499 on continued eastward movement, no fake joint crossing. Both actual closed leaf branches contact Z335.7799, around 0.3001m from real selected leaf at tick 229, unchanged opposite leaf.
- One real same body from west street drives 17.445m X movement along native verge by tick 516, then reaches East stair/living at Y752.9401 by tick 1,487, never changes entry, restarts, teleports or recovers. All 52 East route witnesses reached. Actual same-context rollback and then sealing while already on the reached stair preserves pose/ticks/material. No browser frame evidence.
- Tampered originals, stale/invalid revision, unsafe coordinate or input limits, wrong magic and packet attempts to replace entry/variant reject; all actual old state remains hidden until seal. Wide doorway measured true ±25cm physical controls in preceding ELS2 proof; this live replay verifies the ordinary baseline route and single-body exterior connection through unchanged API.

No public or existing A10 build changed.
