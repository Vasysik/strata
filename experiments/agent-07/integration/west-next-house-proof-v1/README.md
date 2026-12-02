# NWH1 – the next two west houses, actual first-upper-floor physical proof

The A05 producer at `93fab50abe4e1cf94926aca3b9509d9dd8f024c3` supplies the exact source records
(cf9622f9… for 43bd92c4…, 84b9e898… for 69e4affc…). Independently fixed City frontages
from `e7c99a4c157fa290da0cb042b42a604fe4b0e24c` anchor the capsule on the real road centre:
world X/Z metres (-975, 512.50) and (-975, 537.50). Original C1 (-10,5), same unmodified A07
controller as WHP1. No spawns inside the house, teleport, jump, reposition, synthetic floor,
unbounded fallback, clipping exemption, or removed frontage solids.

Each character walks to the source stoop, through the front, vestibule, switchback stair and
first upper landing (+2.80m from the ground vestibule), then into the indicated room on its own two feet.
The full returned per-waypoint traces include pose, material, and tick. In the compact plan the
sleeping alcove is reached through the living room and past the privacy screen. The closed
negative there changes the actual living-room door, not a fictional alcove door. In the family
plan the route enters the upstairs bathroom with the bath and laundry basin; this is not a
claim that the fixtures are interactive. The conserved shell and all new/door prisms have no
positive-volume overlap. For fixed states only: each negative changes exactly one named leaf and
must physically stall for 30 grounded ticks at capsule radius 0.3001 m from that leaf, at the
expected storey, after matching the successful open trajectory point for point until the block.

| Parcel | Actual upper rooms | Open route (checks / ticks / metres) | Fixed front / inner blocks (tick) |
| --- | --- | --- | --- |
| 43bd | sleeping alcove; kitchen | 55 / 1078 / 36.483; 52 / 1088 / 36.821 | 298 / 925; 298 / 1090 |
| 69e4 | bathroom; kitchen | 52 / 1151 / 38.955; 52 / 1254 / 42.439 | 342 / 1153; 342 / 1256 |

All four open runs have zero recoveries. Native & true Node-instantiated WASM agree to 1e-8 on the
full report and each WASM replay is byte-identical. Nine deliberately malformed or mismatched
packet cases per parcel are rejected, including a foreign authentic C1 and mixed genuine base/overlay.
See [build/run receipt](proof-receipt.json) for exact input, output and local binary digests; binary
digests can depend on build paths. Input SHA verification happens before interpretation.

## Reproduce

Use the pinned A05 checkout's tools/metro directory as A05_TOOLS, original source47.zip
SHA256 1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17, west assignment TSV
941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63, and original A03 dev-terrain.json
(containing the manifest and signed C1). The test script will materialize exact compact JSON without a
trailing newline. The Rust package must be used alongside its unchanged WHP1 decoder and original
controller on this proof branch.

```sh
P=experiments/agent-07/integration/west-next-house-proof-v1
python3 "$P/fixtures.py" "$ZIP" "$TSV" "$TERRAIN" "$A05_TOOLS" "$OUT"
cargo +1.85.1 build --release --locked --manifest-path "$P/Cargo.toml"
cargo +1.85.1 build --release --locked --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
for id in 43bd 69e4; do
  "$P/target/release/strata-a07-west-next-house-proof-v1" "$OUT/manifest.bin" "$OUT/host.bin" "$OUT/$id-base.json" "$OUT/$id-house.json" > "$OUT/$id-native.json" || exit 1
done
node "$P/test-next-house.mjs" "$P/target/wasm32-unknown-unknown/release/strata_a07_west_next_house_proof_v1.wasm" "$TERRAIN" "$OUT"
```

Not a browser/player/release admission, world-wide housing claim, dynamic interaction check, or
district-stage capacity verification. Two isolated scenes: 125 retained + 112 new + 13 fixed
leaves = 250 prisms (versus original 127); 205 retained + 263 new + 31 leaves = 499 (versus 209).
Any future streamed stage must substitute rather than append, account for +123/+290 net when the
corresponding complete house is present, and verify its own cap, membership, handoffs, pose and
actual visible/input routes. No AGW2 or AGP1 sources or packages are changed here.
