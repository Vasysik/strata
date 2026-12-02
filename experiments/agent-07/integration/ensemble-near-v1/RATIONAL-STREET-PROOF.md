# AGC3 original-ground street traversal

This diagnostic follows the real four-point terrain-aligned City road from `76394658396ec3325e43446f6f990aaee11c44f3` to verify actual ground movement across all three revised ensemble windows. It does not change physics, install pavement colliders, merge a browser/render package, or infer that the asphalt was displayed. Pavement/sidewalk mesh is a visual layer over the same original source ground.

```sh
python3 tools/metro/export_dev_rational_street.py EXACT_47_ZIP NATIVE_ASSIGNMENTS > rational-street.json
node experiments/agent-07/integration/ensemble-near-v1/test-rational-street.mjs AGC3.wasm dev-terrain.json ensemble-index.json RAW_PARCELS_DIR rational-street.json
```

Use exact AGC3 remapped `cea3e50132b34d8527b22ad3e45a7901b6c130a3030670c2f116e9b303553c81` or local `0e749d7c5aaa20ffb877ae54d2694f8c713695331cd4d045c0ef76537cc4b5c1` as independently verified. The actual street JSON raw SHA-256 is `dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c` excluding the producer's single final newline; domain content `edc3e3009c515ecaadde19e0e9a6b660434d4582bfa2e5d7d12dd2013b22c0e8`. The script checks exact original parcel/tile pins and rejects a tampered road guidance record; the road bytes are never passed into AGC3.

The driver instantiates physics once, spawns once at the proved stationary ground origin and supplies only horizontal world-axis input. The west/middle seal occurs within both covered windows at X near -985 m, and middle/east near -894 m. It requires exact XYZ, ticks, grounded and recovery state at both atomic replacements, and rejects an initial non-overlapping transfer. At every tick it checks there was no reset, jump, recovery or blocked move, samples true source C1 centre height and checks both horizontal track and ground residual. The expected ray/feet residual is not zero because the original character has a nonzero horizontal footprint. No claim for visually correct browser road, sidewalk material response, curb collision, interiors or public deploy comes from this test.

## Verified exact actual-source run

Checker `f139bf272a6af530f77afeb996a5e065056a28a1` passed in Node with common-path remapped AGC3 `cea3e50132b34d8527b22ad3e45a7901b6c130a3030670c2f116e9b303553c81` and independently regenerated exact street bytes. The controller traveled **148.04488 m in 4,371 fixed ticks** across the full four-point source centerline. West→middle swapped at tick 837 and middle→east at tick 4,114, with exact player pose and time across both publications (3,084→3,124→500 active colliders). Maximum off-center error was 4.9994 cm, maximum residual relative to independently sampled original C1 terrain was 2.83 cm, maximum vertical displacement per tick was 0.391 cm. The walk reported zero recoveries or ground losses. Wrong road bytes and an early non-overlapping east transfer were rejected.

This verifies collision continuity on unmodified natural terrain. No statement about drawn asphalt, rendered sidewalk, browser input or road-specific physical friction follows from it.
