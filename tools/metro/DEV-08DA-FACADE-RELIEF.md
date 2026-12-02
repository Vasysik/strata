# Exact HEN3 08da visual relief candidate (DEV only)

The original 08da shell has 238 coplanar exterior panel triangles and 29
authentic window apertures (8 front, 9 rear and 6 on each side). A source
shell is not a blank house: preserve exterior/interior and every aperture
and the actual porch approach. This producer finds openings by differences
in native supporting wall rectangles. It is not keyed to one window grid;
its reusable `model` validates axis-aligned original panel walk-up frames.

The separate overlay contains 29 stepped inward timber returns and sloped
sills, with up to 12 cm outward projection; one 62 cm entry canopy and two
short brackets contact its original above-door shell. Canopy underside
242 cm above the actual sill datum, brackets 227 cm above, with source
door/approach clear. Slope is real mesh, not a texture suggestion.
The assembly does not fill the old windows with new glazing, replace stair
openings or increase the footprint or collision prototype. Panel joints
are material-placement datums, not physical boxes. Geometry fits original
lintel support; structural strength is not claimed.

Primary precedents, not copied 08da dimensions:
[1-464A working multilayer panels, 1967, written sheet 04](https://meganorm.ru/Data2/1/4293778/4293778383.pdf#page=5)
and [1.136-3 timber double-window sections, 1971, sheet 43](https://gostrf.com/normadata/1/4293795/4293795423.pdf#page=43).
The authentic project records report original frame and protective detail
relationships. Projected trim depth, canopy shape, material wear and use
for this individual plot are explicit game design choices, not a building-
code, real Soviet-series or absolute dating claim.

`python3 -B tools/metro/export_dev_facade_relief.py historic-base.json historic-08da.json`
generates canonical JSON plus LF. Run `test_dev_facade_relief.py` with the
same exact source bytes. Result raw SHA (without LF):
`9aef4a3f757fd9907f523cf2136092d4f3c98661f44c4d25f57fa73a3f465e4d`,
96,564 bytes. Schema `STRATA_A00_DEV_FACADE_RELIEF_V1` with signed rational
XYZ cm strings and [i,j,k,material] zero-based triangles. This candidate
contains 119 measured render atoms and 1,428 triangles; original shell,
HEN3 and AGW1 remain unchanged. The 3/4 comparison SVG embeds an actual
software render of the same original shell and overlay from an identical
camera; it is not a game/browser screenshot. Game rendering admission and
GPU comparison remain separate.
