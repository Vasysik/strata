# AGW2 dry connector to the WPD1 pond overlap

Scope: original district roads + exact existing AGW2 controller + shared
unmodified dry ground on the WPD1 side. It is an opt-in witness, not a game
scene, new road, mixed admission, or browser performance result.

The frozen fixture is `agw2-pond-dry-handoff.json`. Its road sequence and
standing-water identity come from the original #47 archive and the independently
tested WPD1 packet (producer and documentation at
`22330c952ba7deffeca7555ec4111adff3862a32`). The 13 original source edges span
364.2765 m by the producer's floored segment metric; minimum full source road
width is 5 m. No all-C-band route exists in the exact source graph under the
same endpoint constraints. No alternate 25 m gap or new pavement is added.
The changed points near the southern face are only a 38 cm inside-road witness,
not a changed road, terrain, or World ID.

## Actual dry replay

Pinned AGW2 WASM `c89a485de0b31435cec52042265f6472ee9f25124cfc86368b396bfef5ad5f73`
runs normal fixed step input from the tower road. One actor walked 339.317 m to
the safe WPD1 dry-side overlap and 678.579 m round trip with 12 paired dry
window transfers. All swaps prove exact previous pose while provisional,
rollback and refusal of stale revision, then reseal while preserving pose and
door state. Ground support stays original with zero recoveries (20,153 ticks
including the initial tower approach, max vertical tick 1.414 cm).

| Outward hop | Exactly authored X,Z witness (cm) |
| --- | --- |
| C→B | -97500, 45000 |
| B→A | -101000, 46000 |
| A→B | -101000, 49000 |
| B→C | -97500, 50000 |
| C→D | -90500, 45500 |
| D→C | -90500, 45000 |

The existing north / HCL gates are untouched. The test drives dry transfer calls
at these witnesses because A10's present direction/Z scheduler does not expose
these six gates for ordinary gameplay. Reverse uses the same points with
from/to reversed; do not add a location-global X-only switch. The exact AGW2
closure for C contains `[-10,4]` and `[-9,4]`, the two WPD1 dry seam records.
Both 11-element north-west/north-east sample vectors are matched byte-for-byte
against original authenticated C1 records, not generated substitutes.

## Remaining integration

The yaw-independent dry overlap rectangle is x=[−924.69,−900.35] m,
z=[400.35,400.49] m. Chosen test center (-924.63,400.38) was reached at
(-924.63713372, 762.16611773, 400.38001533) m in XYZ. This is about 7.13 mm
horizontally and 0.108 mm vertically from the independent WPD1 initial standing
pose. **It is not a same-controller mixed-ground handoff.** The current AGW2
window's authenticated closure contains no wet/mixed cells, and WPD1 cannot
import the existing actor/tick/door state from AGW2. Next proof must prepare
and seal the exact WPD1 mixed natural source in the **same controller** as
the dry actor, without changing original dry C1, while pairing sound terrain
rendering and retention of agw2 actor/door state. Test rollback and return
on the same actor; don't route a user into the separate WPD1 boot scene.
WPD1 retains eight mixed source masks and keeps all 21 source water faces
render-only. The safe dry approach remains above the original true shore and
there is no walking in water. Missing southern source means unknown
continuation, not a bank or a dam. Neither this fixture nor the existing WPD1
isolated check is a browser pass for the single-scene route.

## Reproduce

```sh
P=tools/metro
python3 "$P/test_dev_agw2_pond_dry_handoff.py" \
  "$P/agw2-pond-dry-handoff.json" actual47.zip dev-terrain.json west-pond.json

node "$P/test-dev-agw2-pond-dry.mjs" AGW2_PLAYER AGW1_PLAYER OVERLAY_DIR \
  strata-agw2-runtime.wasm west-pond.json "$P/agw2-pond-dry-handoff.json"
```

AGW2_PLAYER uses the real AGW2 A10 `west-source-v2.mjs`, its import
closure and `successor-input/agc3-ensemble-receipt.json`. AGW1_PLAYER is the
exact pre-existing materialized source fixture (not just URL-only extracted
ZIP), with original 37 parcel JSONs and pinned historical/00A and hillside
JSONs available under `successor-input`. OVERLAY_DIR contains the actual
unpadded A05 overlays as `b481-expected.json` and `736c-expected.json`,
matched by the unchanged A10 decoder and A07 imports.
