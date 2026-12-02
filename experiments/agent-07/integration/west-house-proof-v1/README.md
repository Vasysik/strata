# WHP1 – two west homes: fixed physical proof

Independent A07 diagnostic, not an AGW1 change, playable package, occupancy
certificate, dynamic door, or browser test. Uses the same unchanged controller.
Both layouts use one original uncut C1 tile and the exact A05 source. The base
contributes 205 prisms; four named internal deck digests are replaced. All
exterior shell pieces remain. Updated static and fixed door payloads are checked
against true positive-volume intersections; no fallback boxes. The closed run
changes only the original front-door leaf and must end with a matching open
prefix and physical contact at the front.

Source: A05 `3b5974800fb1559f61171651d9ad7953a828160e`,
`tools/metro/DEV-WEST-HOUSE-STAGE.md`. Use the matching original ZIP + native
assignments TSV + 954d2031… index to invoke the A05 producer. To obtain each exact
base, call `open_ensemble(zip_bytes, assignments_bytes, original_index_bytes)`
and use the final callable on that house's full parcel ID. Save `canonical(base)`
and `canonical(house)` without LF. The overlays are `houses[1]` and `houses[2]`.
Decode the manifest_b64 and host's record_b64 directly from the unmodified A03
`dev-terrain.json`.

```sh
P=experiments/agent-07/integration/west-house-proof-v1
cargo +1.85.1 build --release --locked --manifest-path "$P/Cargo.toml"
cargo +1.85.1 build --release --locked --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
"$P/target/release/strata-a07-west-house-proof-v1" MANIFEST HOST-C1 BASE OVERLAY > native.json
node "$P/test-west-house.mjs" "$P/target/wasm32-unknown-unknown/release/strata_a07_west_house_proof_v1.wasm" DEV-TERRAIN HOST BASE OVERLAY native.json
```

HOST is `-11,5` for b481, `-10,5` for 736c. Native and the actual locally
built WASM (`42c29b15c8484a1e46067241ac8842a6ad3f22f642d2b42e3b1253dc5139d4ba`, not
a common-path build) agree to 1e-8 throughout each receipt. All four open runs
have zero recovery, jump, teleport or forced reposition; every witness is
followed from the physical natural street spawn at ordinary speed. In each
run the test mutates each of the four blobs, tests trailing bytes and the other
authentic tile, and all are rejected.

| House | Solids | Route | Witnesses/ticks/metres |
|---|---:|---|---|
| b481 | 457 | First upstairs kitchen | 54 / 1256 / 42.4544 |
| b481 | 457 | First upstairs WC | 54 / 1196 / 40.4244 |
| 736c | 480 | First upstairs kitchen | 52 / 1311 / 44.3676 |
| 736c | 480 | First upstairs pantry | 52 / 1255 / 42.4730 |

Both fixed closed fronts stop the real actor 0.3001 m from the chosen
closed leaf after 30 stationary ticks; b481 tick 344, 736c tick 348.

AGW1 read-only note: replacing the old 209-solid shells (not appending) adds
248 and 271 respectively. The existing west 3258 -> 3506 fits, middle
3500 -> 3771 exceeds the fixed 3600 cap and must not be published with this
composition. Narrow candidate bands [-1100,-1000], [-1020,-970], [-980,-900]
have original catalogue whole-parcel counts 15/13/15 and conservative all-prism
upper bounds 2645/2273/3169 including replacements and where applicable all 392
heavy overlay prisms. The bands are a capacity finding, not an admitted stage:
an original-ground connector, exact closed tile/parcel membership with added
frontage bounds, cross-parcel nonoverlap, body safety at handoff, and preserved
HCL exit require independent testing.
