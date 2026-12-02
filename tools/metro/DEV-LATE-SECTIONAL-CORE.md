# Later 8-storey sectional entrance and vertical core

Development alternate of lot `6fed7568…`, not a replacement of the already
accepted AGC4 tower at the same parcel, or any of the 08da/HCL1 packages.
The base is City's exact later prototype from
`62eb4de5cdb561352bf207e654d0574e263d4be7`, envelope no-LF canonical
SHA256 `abc534786f49a915e4dc39bb91e65aceade33d870df4373ef0aba0a12f76952c`.
Original facade, lintels, footings, base, supported upper plates and roof
are retained. No opening is cut in old bearing fabric. Null actual calendar
and climate are kept null.

- An outward weathered steel outer leaf serves the source-frontage verge
  stair and elbow foyer. The second boundary is an independent interior leaf
  to the side lift lobby. Stairs branch from the foyer. Neither boundary is
  proof of a heated climate vestibule or a smoke compartment. There is only
  64 cm of straight landing depth before the first flight along that core;
  we did not manufacture a 1.2 m straight vestibule or call it compliant.
- Seven floor connections (14 flights) use 110 cm flights, a 123 cm
  intermediate landing, 17–18 cm risers and 32–33 cm treads, a supported
  central spine and an end wall. They occupy the exact City reserved openings.
  Small forelanding/side infills are in that reserve only. Protected guard
  edges and distinct nonbearing lobby/reveal work are modeled and separate
  from the bearing-intended geometric roles; no real loads are certified.
- Eight actual physical lift landing panels keep the shaft unavailable.
  The measured enclosure is 148×184 cm inside and its standing apron has
  an exact retained-deck footprint 140 cm deep. The usable lift and any
  attempt to open it remain **blocked**: the inherited bottom slab has
  no pit, no authenticated subsurface clearance exists, and the original
  roof above the top floor leaves 265 cm to its soffit, with no specified
  equipment/headroom envelope or authorized roof alteration. No bogus
  underground door, cabin, machinery, or available lift is generated.

The source is compared conditionally with the [issued text of II-Л.1-71*
as amended](https://meganorm.ru/Data2/1/4293823/4293823188.htm): §4.16 height
screen uses actual top floor vs a native approach proxy, not a falsely
approved sidewalk; §4.19 controls candidate landing dimensions; §§5.13/Table
12 and 5.17 stair geometry; §5.25 Table 12a climate/temperature conditions,
with effective dates separated from fictional chronology; §5.33 outward
door/closer rule, without claiming closers. The comparison gate rejects civil
dates outside 1979-01-01 through 1986-06-30; the [next historical
standard](https://meganorm.ru/Data2/1/4293793/4293793708.htm), effective
1986-07-01, is not backdated or mixed in. It also rejects a tall comparison
case without a separate lift reserve. This is not a whole-building code
certificate, fire escape plan, or apartment layout.

## Reproduce / integrate

    python3 tools/metro/export_dev_late_sectional_core.py source47.zip assignments.tsv
    python3 tools/metro/test_dev_late_sectional_core.py source47.zip assignments.tsv

Inputs are exact original #47 Actions artifact 15641783493 with SHA256
`1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`
and original west TSV SHA256
`941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63`.
Output no-LF raw SHA256
`9364fceb648346e1a19de587068b30ff2101a705cab680f4e1d87553d7a67cad`.
X,Z are rational integer numerators / 1,000,000 cm on routes and solids;
Y is cm. `geometry` is static only; select one exact mesh and collider
state per `doors` entry (always 'closed' for the eight locked shaft
panels). Concatenate `road_and_forecourt` and `stair_routes` for the
entrance-to-eighth-floor geometry witness; `locked_lift_landing_routes`
are alternate paths ending on each protected landing before a locked
panel. Not a browser, A07 CPU/WASM, interaction, engineering, or compliance
pass. Session authority must keep City alternate distinct from current
AGC4 and fail on unexpected sources.
