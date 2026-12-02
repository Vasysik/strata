# Exact hillside podval excavation: DEV terrain replacement

Companion to [the source-bound podval](DEV-HILLSIDE-PODVAL.md) on lot
`dd635642…`. This replaces the **surface mesh** of selected DEV C1 chunk
`(-9,5)` inside an atomic runtime transaction, not the source C1 record.
No renderer, terrain carrier, physics engine, or canonical world code is edited.

Run alongside the podval exporter with the same exact three inputs:

    python3 tools/metro/export_dev_hillside_excavation.py actual47.zip lot-assignments.tsv dev-terrain.json
    python3 tools/metro/test_dev_hillside_excavation.py actual47.zip lot-assignments.tsv dev-terrain.json

Canonical raw output no LF:
`c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9`.
The original housing-cellar output and original natural carrier hashes are
in the receipt; the original carrier byte blob is not regenerated or modified.

The exact cut is X -89700..-88650, Z 50550..51950 and floor Y 76510 cm,
matching the underside of the basement raft. It uses inherited 10 m triangles,
not resampled or rounded versions of the A03 world. C1 surface extents in the
mask are 76628.10..76748.85 cm (distinct from the unquantized A03 grade shown
in the podval design). The triangle packet contains 230 retained source-top
faces, 28 sidewall faces and 14 engineered bed faces. Retained top elevations
stay coplanar to their original source triangles. Opposite directed interior
edges pair exactly; all 40 outer edges equal the original signed XYZ segments,
including 30 segments independently checked against the three available
adjacent original C1 records. No retained ground intersects the positive-area
mask or caps the basement stairs.

All axes use X,Z,Y ordered rational centimeter pairs [numerator, denominator].
Each indexed triangle names one of three surface roles: natural-retained,
engineered-cut-wall, engineered-bed. Future graphics and collision must
consume the same vertex and index arrays (account for coordinate handedness).
The runtime must remove the original target chunk's top mesh/physics when it
commits this complete replacement, preserve neighboring chunks untouched, and
publish cut and source-validated foundation together. Do not layer this on top
of still-colliding terrain. This artifact alone is not playable, admits no
building, and does not resolve groundwater or real load-bearing conditions.
