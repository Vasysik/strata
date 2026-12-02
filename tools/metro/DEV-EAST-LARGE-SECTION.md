# Exact East 5-storey sectional panel candidate

Two modes share a single full-size architecture grammar. Both are a
source-bound **future construction design**, never evidence of people/units
actually moved or any opened game slot. No AGW1, 08da, canonical world, native
A04 data, parent reservation or other runtime inputs are modified.

| Mode | Source and mass | Planned units | Status |
| --- | --- | ---: | --- |
| Current source one-section fallback | 0621eecc… native 18×15 m lot; 17×13 m building | 15 | Independent complete section; unauthorised 7 m neighbor strip ruled out |
| City exact parent alternative | 99c30bc1… assignment on reserved 35×15 m parent; attached 34.5×13 m mass | 30 | Two geometric sections; not an applied replacement |

Each source-grounded section has three per-floor units (two one-room front
units and one rear unit with two bedrooms), bathing/utility spaces repeating
vertically, a full kitchen worktop and purposeful furniture zones,
source-bound door thresholds and direct facade openings. Five floors at
2.70 m pitch with 2.50 m modeled clear soffit. Stair flights clear 1.12 m
with 1.30 m midlanding, 34–35 cm tread runs, and 16–17 cm risers.
All wet zones are geometrically stacked; utilities, actual fixtures or
street service connection are not authorized. The algorithm is informed by
early industrial settlement design, not an asserted replica, civil date
assignment, fire compliance or engineering certification.

For the attached version the original historical allocation remains +108
raw units at source epoch 3, not 30 attached apartments worth of literal
population. Both independently verified foundations terminate at the same
common sill 75024 cm. The roof datum is 76374 cm. The 50 cm weather joint
uses separate, nonbearing closure geometry; party/end walls remain solid and
there is no fictitious inhabited, fire-rated or playable cross-section passage.
Native ingress witnesses start at the genuine 8 m street verge, X/Z/Y cm
(57325,32905,75052) and (59075,32905,75064), then approach two literal
entrance leaves with opposite hinge placement and individually measured stoops.
Faces and collision carry the same source geometry. For runtime, choose one
mesh + matching solid per door. All routes have 205 cm swept body geometry
witnesses and exact closed-state blocking witnesses, but no A07 or browser
run was performed for this package.

The source size bottleneck was decided upstream: [Planner::lot at
1ff6e77](https://github.com/Vasysik/strata/blob/1ff6e77ad485a3d9fae6f1e2a154e15536ecf074/strata-history/src/organic.rs#L477-L496)
has an 1800×1500 cm ordinary housing template. Earlier A05 did not shrink a
larger authored parcel. City independently selected a suitable draft initial
35×15 m parent with contiguous two-segment frontage and no unrelated-lot
overlap. The original source and existing live scope are preserved.

## Reproduce

    python3 tools/metro/export_dev_large_sectional_candidate.py source47.zip lot-assignments-east-0_0.tsv
    python3 tools/metro/export_dev_large_sectional_candidate.py source47.zip lot-assignments-east-0_0.tsv --parent-reserve tools/metro/east-99c-planned-housing-reserve.json
    python3 tools/metro/test_dev_large_sectional_candidate.py source47.zip lot-assignments-east-0_0.tsv tools/metro/east-99c-planned-housing-reserve.json

- Original #47 artifact 15641783493 ZIP: `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`.
- Native east TSV: `4a1ef459d24114a1ae978749cd6420fe80889df8ea2c9b84ecda934f02f399a2`.
- City exact no-LF parent reserve: `d6d6d75896fdf016ba3468e3c12428f25fe709ddfaf66b8225da13efe78f0e83`.
- One section raw no-LF: `f2b16e06dc40ff96e4c2788da779a9ac7f4cd08752d71ade1c03be3c381ea4a1`.
- Two sections raw no-LF: `5bf20b20727f7c1dbbd63120b43ce93633d886c5afdcd0a3d1a13d2510aff0b7`.
