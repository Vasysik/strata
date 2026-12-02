# AGP1: same-controller original west district to authenticated mixed pond

Independent opt-in A07 DEV stage. No changes to AGW2, WPD1, released game or
004. This is not a browser/renderer pass. The extension is the original AGW2
C window plus the bounded WPD1 northern/shore path, on a single unchanged
`Controller`: same exact dry C parcel definitions, 3 unchanged dry C1 records,
3113 effective construction prisms, 00A/08da latch states and independent
rollback. Mixed natural samples remain a distinct material 3; they are not
repackaged as dry C1. The 21 standing-water faces are validated source
render metadata only, and are never passed to physical World. Southern unknown
land and water extent are not fabricated. No swimming, no actual contact with
water, no walkable water, and no natural shore remesh are claimed.

## Side-by-side blueprints and stage wire

ASCII `AGP1` + the exact AGW2 context/cluster/index, revision, band, entry,
fixed/dynamic state fields and source records, with 4 MiB packet limit.
Original dry modes retain -12/-11/-10/-9. New band -8 uses exactly the
original -10 C roster (3 dry records), same 00A + 736c overlay and 3113
prisms, appended with a u32 LE length followed by 22,128 exact WPD1 JSON
bytes. No duplicate terrain or forked controller. The source-bound adapter
verifies the original eight masks, original A03 plane samples, both original
seam vectors and all mixed height joins. No old C1 hash can change. Read 26/27
are original mixed terrain blocks and source render-only standing-water faces
(8/21 when active, 0/0 otherwise). Read 20 still counts the exact ORIGINAL
dry C1 tiles. Existing read fields 0..25 and rollback conventions remain
the same. Symbol prefix is `a07_pond_handoff_`; never call WPD1 or use a separate
player/tick.

No direct pond boot. C↔P crosses only on grounded material 1, while the
controller physically fits in overlap x[-924.69,-900.35], z[400.35,400.49]m
and has identical actual support and pose. No P→other window and no P→C
from a mixed foothold. The actor in P can still walk the original C window
and the safe WPD1 path, not the whole generated mixed terrain rectangle.
Production A10 should stage both exact GPU halves early and only seal at a
verified overlap. The current 14cm metadata overlap is narrow; do not assume
the fixed-step test's adaptive route validates timing with ordinary WASD.
Do not snap/auto-respawn the actor or bypass the stage if a frame misses
this area. Keep old exact C1 and align water render-only primitives separately.

## Reproduction and proof

Versions/pins:
- A07 compiled `862219126234bac2ddcd6797bae5a6c2b7b7782d`, Rust 1.85.1.
- City exact dry fixture
  `1127b4d34a9570a686039ae54a1f4aa31d5209fa:tools/metro/agw2-pond-dry-handoff.json`,
  raw `0a6c17d6c11f798e64e679905788f60664dc1db691cea8fcd518f0e1cc3803c7`.
- WPD1 original exact raw
  `e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03`,
  `22330c952ba7deffeca7555ec4111adff3862a32:tools/metro/export_dev_west_pond_access.py`.
- Use the exact 37 original canonical parcels, frozen b481/736c overlays,
  exact inherited AGW2 raw manifest/C1/etc. Inputs follow the City offline
  dry proof fixture. No new source asset reinterpretation.

```sh
P=experiments/agent-07/integration/west-pond-handoff-v1
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
WASM="$P/target/wasm32-unknown-unknown/release/strata_a07_west_pond_handoff_v1.wasm"
node "$P/test-mixed-west-pond.mjs" AGW2_PLAYER AGW1_PLAYER OVERLAY_DIR "$WASM" WPD1_RAW CITY_FIXTURE ./packets
cargo +1.85.1 run --locked --release --manifest-path "$P/Cargo.toml" --example replay-tape -- ./packets
```

Observed local WASM
`32d0964c5573d1c9ad7f104676866bf578dfa8771910052b3cde3a385fec6120` PASS.
One actor physically closes 00A using nonce 1 from the exact landing, returns
to the original tower street, walks 339.3174m to the exact existing exchange
point (-924.6371337,762.1661177,400.3800153), and enters P with identical
position/tick10820 before and after atomic seal. Travels another 109.3085m to
actual dry bank (-900.0001895,756.7463882,315.3683078), then returns to the
tower road in the same actor. Both passes over z400 vertical step ~2.03mm,
max mixed-route vertical step 6.49mm, max source-triangle support residual
3.46cm. Whole measured street/bank roundtrip 897.302m; 27,311 fixed ticks
including the initial door visit, 15 rollback/reseal operations, no reset,
jump or recovery and sealed original 00A nonce=1 remains. Further southward
inputs fail without position/tick changes more than 12m from actual shore.
WASM rejects direct mixed boot, early transfer, unauthorized wet detach,
tampered old C1 on either seam, tampered and self-rehashed wet masks, stale
rev, malformed extra lengths, trailing bytes and attempts to rewrite old
door latches. Native replay matches 27,554 commands, 27,387 attempted advance
calls and 243 full 28-field samples within 1e-8.
