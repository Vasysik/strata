# Exact 08da interior contours: floor, soffit, window depth

Separate source-bound overlay for the exact Windows AGW1 08da house.
**No changes to HEN3, AGW2, old exterior geometry, old leaves, stairs,
controllers, physics or world.** Not packaged or a GPU/browser result.

## Measured defects

- At the Windows AGW1 vestibule camera, earth appeared as the physical
  ground floor: the original `base-slab` is a collider only and had **no**
  ground top draw plane. The source top is y=76785 cm, x=-99072.84 to
  -98294.16, z=50654 to 51845. The exact missing top now uses that same
  registered plane, roof footprint and previous solid, with no new
  hidden collision. Highest exact native ground in the same polygon is
  10.434 cm below the top, before ≤1cm carrier rounding.
- Upstairs, the windows in the original shell are deliberate openings,
  not all collision leaks. Their finishes were missing: the source facade
  only has outer planes, no volume around the sash from inside. The first
  upper kitchen rear aperture is 240 cm nominal width × 133 cm high with
  18.54 cm inherited jamb depth. Outer x=-98294.16 cm, z50732.606..50973.188,
  sill/head y77150..77283 cm. All 29 exact windows are found by two matching
  wall-sill/head records, not a freehand wall patch. The primary entry is
  not a sill/head pair and remains the existing open-and-closed live door.
- Top-storey demountable partitions end 10 cm below the roof underside
  at y=77625 cm; this is an internal visual gap, not an intentional
  window or egress. Add 18 render-only caps only above their own extent and
  one actual soffit plane. Lower stairs and roof/inner voids are untouched.

## Handoff

`opaque` is a separate material/index batch (ground terrazzo, original
inside wall depths with subdued limewash/plaster/oil paint variation,
sills, heads, jambs and 2cm solid-render timber sash). Inner half of the
inherited wall only, compatible with an exterior facade layer ending at
the outer half; no duplicate outside timber frame artifact is required.
`translucent` is a separate alpha pass for the exact first upper kitchen
window only, an explicitly authored intact appearance and not claimed
historical damage/condition. Keep visible light and ability to see
through it; a renderer without working depth-tested blend should omit
the translucent packet, not replace it with an opaque blue plug. Other
window glass states are intentionally unclassified, not assigned broken
or intact blindly. Glass is **not** a tested physical barrier. All old
doors retain their mesh pairs and exact collision.

X and Z are signed numerators divided by 1,000,000 cm; Y is integer cm.
Render proof from native first upper kitchen standing eye at
(-98397.84,51082,77229) X/Z/Y: clean ray through the targeted pane,
adjacent rear pier hits genuine inside plaster. From the ground source
vestibule, ordinary standing eye down contacts terrazzo y76785 first.
Visual cap extents were checked against 60cm body × 205cm standing
union sweeps along doors, stair and apartment paths. These independent
geometric tests are not a substitute for an exact A02 standing
before/after browser pair and normal frame-time checks.

    python3 tools/metro/export_dev_08da_interior_contours.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json
    python3 tools/metro/test_dev_08da_interior_contours.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json

The first three inputs match [historic source pins](DEV-HISTORIC-HOUSES.md).
Raw no-LF overlay SHA:
`48c3df1672971ab26e6b450452985ed78a689c4782f3a793e38f5af3b2fdd906`.
