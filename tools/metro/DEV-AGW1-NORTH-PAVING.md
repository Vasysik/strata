# AGW1 northern authored pavement (render only)

```
python3 -B tools/metro/export_dev_agw1_north_paving.py source47.zip assignments.tsv agc2-cluster-index.json dev-terrain.json west-one-world-preflight.json
python3 -B tools/metro/test_dev_agw1_north_paving.py source47.zip assignments.tsv agc2-cluster-index.json dev-terrain.json west-one-world-preflight.json
```

The producer checks the unchanged #47 ZIP, actual assignments, original dry
C1 carrier and spatial witness. It emits only the 12 preflight north
streets, with original 5m/8m source widths and compact beveled junctions.
Four legs are cropped at original C1 z=60000cm; the entire physical witness
at z=59900 and its 1.20m swept width remain covered. Transition caps are
1.2m continuations within the same exact end street records. No road is
invented on the 185m unpaved alternative or on the 9.375m natural
connector to the original western paved section.

The output `agw1-north-paving.json` is canonical no-LF JSON, 13,045 bytes,
plain SHA-256 `f63791c830fad8a515213106ca675b0c1452844c6fc291a21da87f8e28ab6ddf`.
CLI prints the same object followed by LF. Content digest
`7d5d09cfc650bec51a0e377ac0bd1f0c06246ff47a0e538105d27112d7e172f7`.
Schema `STRATA_A00_DEV_AGW1_NORTH_PAVING_V1`. Coordinates are strings
`[X,Y,Z]` in signed exact rational centimeters, triangles zero-based
`[i,j,k,material]`, with upward winding. Materials
`weathered-asphalt-authored-north-v1` (99 triangles) and
`worn-asphalt-authored-junction-v1` (6). Independent regression measured
72 unique rational vertices and 139 paired internal edges. No intersections
with the original west paving or entire protected HCL1 source parcel.
Every vertex equals native A03 plane height; unchanged original C1 runtime
quantization remains independent. Render on its corresponding natural
planes (visual depth bias only), not as a terrain replacement or collider.

This fixture does not edit the HCL1 cut, HEN3, original western road, any
physical path, AGW1 compiler or original 004. Browser/runtime verification
is separate.
