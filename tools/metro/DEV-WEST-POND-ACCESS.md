# West authentic standing water: switchback source access

The real #47 A03 standing component (kind 4, Y=75598 cm) reaches within
96.98 m of the West DEV dry carrier's southern border. This is a staged
mixed-terrain bundle, not a released level, new culvert, or flowing river mesh.

```sh
python3 tools/metro/export_dev_west_pond_access.py actual47.zip dev-terrain.json > west-pond.json
python3 tools/metro/export_dev_west_pond_access.py actual47.zip dev-terrain.json --verify west-pond.json
python3 tools/metro/test_dev_west_pond_access.py actual47.zip dev-terrain.json
```

Source archive #47 15641783493, SHA-256 `1b3d72ae…124b4c17`; the original
West C1 rectangle `[-11,4,-8,5]` dry carrier must match raw SHA-256
`67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c`.
Staged result commitment:
`d90444c4c2ad0eb25538596d8f3f87623e42b62a31aeeaf459cf5e24a40275bc`.

## Route and footprint

From the tower's authored street center at `(-96250,45000)` XZ cm, a
connected 13-leg district-1 street route stays inside the old dry extent and
ends at `(-90000,40000)` XZ cm. Its planar length is 364.28 m, not the
96.98 m straight-line distance from the playable boundary to the water.
All 13 source center strips (minimum nominal width 1.6 m) clear the lot and
actual standing-water polygons; A10/A07 have not walked or checked colliders
on this route. From that authored street end a 2 m wide, 85 m natural strip
reaches the viewing point `[-90000,75669.4,31500]` XYZ cm. Maximum exact
terrain slope is about 8.06%. The full width clears original lots, standing
water, and nominal source channel strips, but deliberately retains the
original conservative mixed-water flags. A 165 cm eye at the viewing point
has exact terrain line of sight to `[-90000,75598,30150]` XYZ cm on the
original surface. No walk-in-water or hydraulic claim.

## Mixed import

The eight chunks `x=-10,-9, z=0...3` cover the entire known component.
Unmodified natural elevation is sampled on the original C1 spacing and
triangle diagonal (11x11, 10 m, NE-SW); this packet never changes or
relabels the original dry C1 records. Both boundary sample vectors at
`z=40000` exactly equal the existing dry record bytes. The old dry-only
API rejects all eight exact original wet/mixed cells. Separate standing
triangles share exact rational boundary edges in the new set. Their source
member digest, original 32-byte terrain corners and original channel/wet
metadata are retained. The known water component reaches `z=0`; neighboring
source region `(-1,-1)` is absent from #47. Treat that boundary as unknown
continuation, never fabricate a bank or dam. Do not duplicate the original
terrain mesh or promote the water surface to walkable terrain.

The stage validator regenerates from the exact source archive + original
West carrier, rejects tampered records/geometry/mask/seam claims even if
rehashed, and **does not** grant game admission. Actual A10 runtime and A07
mixed wet/shore admission, lot/road collision traversal and handling the
archive boundary are separate work. Canonical 004 remains untouched.
