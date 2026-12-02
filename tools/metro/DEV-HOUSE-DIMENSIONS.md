# Dimensional audit of the preserved HEN3 residential inputs

These measurements come from pinned source slabs, actual partition and room records,
and the existing A05 stair profile, not camera images or scaling a screenshot.
No HEN3, AGW1, AGD5, façade overlay, or browser data moved. All units are metric.

| Source shell | Front × depth | Gross plate | Storeys / roof above entry | Living / bedroom / kitchen | Clear hall |
|---|---:|---:|---:|---:|---:|
| 08da | 11.91 × 7.78 m | 92.66 m² | 3 / 8.50 m | 16.53 / 17.57 / 7.58 m² | 1.85 m |
| b481 | 15.87 × 7.73 m | 122.68 m² | 5 / 14.10 m | 23.14 / 24.53 / 10.33 m² | 1.98 m |
| 736c | 15.87 × 9.80 m | 155.53 m² | 5 / 14.10 m | 29.70 / 31.69 / 14.76 m² | 1.98 m |

All have 2.80 m floor-to-floor, 2.70 m to the structural deck soffit on
non-top floors and 2.80 m to the top roof underside, no finished suspended
ceiling measured. Stair flight 1.12 m; landing benchmark 1.20 m; treads
32 cm and risers 17–18 cm. Each is one modeled dwelling per floor on a
single stair core, **not** a multi-section 1-335A/1-464A block. The core/outer
volume is the diagnosed mismatch, not a low ceiling or subminimum kitchen.

## Documentary comparisons

- The [1964 original 1-335А architectural detail album](https://djvu.online/file/G909HfGVyZN6X)
  includes named standard floor sheet/sections (for example 1-2-3) and refers
  to a separately drawn full staircase (АСМ-22). The [archived original album
  I listing for 1-335А-2](https://dwg.ru/dnl/15134) identifies the 100-unit
  variant, not the whole range. Do not copy overall axes or ceiling numbers
  from illegible OCR or treat that capital 100-unit project as the standard
  size of every compact home.
- The [1966 1-464А official Album V, Part 1-М factory drawings, sheet 9](https://meganorm.ru/Data2/1/4293778/4293778382.pdf#page=10)
  identify the room-scale element exemplar ПУ2, 5700 × 2580 mm on its
  test plan. That is one slab product, not the house or finished-room size.
  See also [the specific 1967 original window panel product sheets](https://meganorm.ru/Data2/1/4293778/4293778383.pdf#page=5)
  and [Banykin's 1963 contemporary project account](https://djvu.online/file/XDaYVH2GV4W4c)
  for multi-dwelling floor sections and different panel systems. Neither 5700
  mm nor a student reproduction of a note becomes a universal pitch rule.
- In the [II-Л.1-62 issued text](https://meganorm.ru/Data2/1/4293800/4293800719.htm),
  §1.16 uses 2.50 m finished height with ±2% modular tolerance; §2.5 makes
  common room ≥15 m² for this comparison, §2.9 makes an ordinary kitchen
  ≥6 m² and 1.60 m wide; §2.14 distinguishes 1.20 m straight vs 1.30 m
  turned hall; §1.35/Table 3 and §1.37 cover the flight and landings.
  2.70 m structural clear exceeds 2.50 m nominal by 20 cm; we do **not**
  claim that a 2.70 m finished room would comply with that historical
  bounded target or that a hidden ceiling already exists.
- In [II-Л.1-71* consolidated issued text](https://meganorm.ru/Data2/1/4293823/4293823188.htm),
  §§3.36, 3.39 and 3.49 give the scoped 15 m² two-room common-room, ordinary
  7 m² kitchen, and 1.40 m hall comparators; §5.13/Table 12 and §5.17
  cover flight/landing. Do not combine source epochs with actual civil
  dates, climatic exceptions, finished height or compliance.

## Exact production correction

The new opt-in generator gate keeps these as compact original buildings and
rejects reusing a thin slab as a **requested larger two-bank multi-section
prototype**. The design brief—not a historical standard—allocates depth
1096 cm = 450 + 450 cm room banks + 140 cm common circulation + 20 cm
internal divisions + 2×18 cm outer walls. It needs two independently
supported and connected sections and at least three separately modeled
dwellings per section floor. The current three lack 318, 323, and 116 cm
respectively for this specific depth profile, plus no second supported
core and only one dwelling per floor. The solution for a larger model is an
actual deeper footprint or a source-authorized combined development lot with
real frontage, supports and stairs; never horizontally inflate these rooms,
shrink the player or republish the baseline as a larger panel block.

    python3 tools/metro/export_dev_house_dimension_audit.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json
    python3 tools/metro/test_dev_house_dimension_audit.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json

Source pins match [historic house inputs](DEV-HISTORIC-HOUSES.md), and the
audit additionally validates exact original outputs and all three parent
shells. No-LF raw audit SHA256:
`b8a94dd41e0478818aa8bf77c9755bdeab74fc82d52b4f469403123e0f0655a0`.
