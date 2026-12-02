# AGW2 source-bound west coverage, DEV only

A separate A07 stage. Does not change original terrain, the fixed 3600 collider
budget, the WASM controller, the original AGW1 package, or engine version 004.
WHP1 standalone is the test for the new houses' closed-front controls. In this
combined candidate their front and internal leaves are fixed open. Only the
previously authenticated 08da exterior and 00A interior leaves remain dynamic.

| Band | Stage code | X metres | Closed C1 | Parcel records | Prisms |
|---|---:|---|---|---:|---:|
| A | -12 | [-1100,-1000] | -11,4 / -11,5 / -10,4 | 15 | 2614 |
| B | -11 | [-1020,-970] | -11,4 / -11,5 / -10,4 / -10,5 | 13 | 1496 |
| C | -10 | [-980,-900] | -10,4 / -10,5 / -9,4 | 15 | 3113 |
| D | -9 | [-910,-700] | -10,4 / -10,5 / -9,4 / -9,5 / -8,4 / -8,5 | 6 | 820 |

All bands have world z400..600; the body is kept 35cm inside. The closed C1
set includes source supports beyond the band where needed. B contains all 253
08da prisms and 48 clipped 00A overlay prisms; C contains all 392 00A overlay
prisms. A mounts b481 (457) and C mounts 736c (480), replacing each original
shell's four specifically named interior decks with A05 geometry, never
appending both internal solutions. D retains exact HCL1 C1 replacement and
94 structural prisms. Admission rejects missing, extra, duplicate, mixed or
tampered source. Adjacent-band transfers require real grounded original support,
unchanged exact pose and contact and no overlap in either window. Committing
provisionally keeps the old visible state and disables advancing; rollback and
seal keep pose/tick/support intact. Both original dynamic leaf nonces persist
while detached. No renderer, device performance, public network or browser
acceptance claimed.

ASCII `AGW2`, original AGW1 cluster/index/context pins, LE revision/web-band
code and boot/door variant fields. Packet payload retains its exact original
manifest, closed original C1 type-10 records and canonical full base parcels.
Layer order: original 00A authored bytes when tower present, original 08da when
present, exact b481/736c authored overlay when the corresponding full source
parcel is required, ordered by ParcelId, then original HCL1 cut/lower/upper
when closed support includes its host. Both new overlays are independently
pinned complete canonical bytes; renderer must expand the closure bounds to
include the authentic front stoop as `west_fixed::source` does.
Exports `a07_unified2_*` are separate; selector 24/25 report b481/736c
physical prism counts after seal, not availability before. Original selectors
remain intact. Boot 0 original core in A; 1 original source tower in C;
2 civic in D; 3 08da in B; 4 hillside in D.

Reproduce with Rust 1.85.1:

```sh
P=experiments/agent-07/integration/west-unified-v2
cargo +1.85.1 build --release --locked --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
WASM="$P/target/wasm32-unknown-unknown/release/strata_a07_west_unified_v2.wasm"
node "$P/test-west-unified.mjs" "$WASM" DEV_TERRAIN ENSEMBLE_INDEX PARCEL_DIRECTORY HEAVY_00A HISTORIC_08DA CUT LOWER UPPER OLD_NORTH_ROUTE B481_EXACT H736_EXACT CITY_CONNECTOR ./packets
cargo +1.85.1 run --release --locked --manifest-path "$P/Cargo.toml" --example replay-tape -- ./packets
```

All legacy bytes are those from AGW1, including original north route
raw 428702e5… and A03 eight-tile carrier. New fixed house files use the exact
canonical A05 inputs from WHP1 and `tools/metro/DEV-WEST-HOUSE-STAGE.md`
(overlay raw b481 6ecfce6e…, 736c 9f573b1e…). The City connector is the exact
GitHub blob `841462fe1b2f35f2525c4e429981a97666460cd3:tools/metro/agw2-authored-connector.json`,
raw `deb92bef0c3562886fd14aba21af3453e0f1e7ab6de2b16a5671fc82ea593225`.
Do not use the unauthored 25m cross-link. The test validates actual C1 heights
on the original street lines and the six attested forward transfer witnesses.

Local locked WASM raw
`0acbb90e17a75b9c5a63a8f42b98f050a696a13f6923322f8e0fe79b836cb633` PASS:
one actor leaves the old 08da approach after physically closing its exterior
leaf, walks both 5-storey source homes to their first upstairs kitchens (54+52
route witnesses; feet Y772.4301 and Y770.2601), descends the actual retained
HCL1 cellar to Y765.4001 and climbs out, returns to 08da and physically hits
the still closed remounted leaf. Whole continuous round trip 1099.8815m /
32,927 fixed ticks / eight swaps / four rollback-reseals / zero recoveries.
Independent old 00A regression in the same binary closes and physically blocks
at x-964.6119, reopens and reaches the real old kitchen at Y766.3701 / 768
ticks, zero recoveries. Rust native replay of the exact command tape checks
33,794 calls (33,705 advance attempts, including denied provisional steps)
plus 289 pose samples, all matching within 1e-8.
