# Development hydrology and sealed service sleeve

Inputs are exact #47 artifact 15641783493, untouched A03 near terrain and
standing-water data, and, for the sleeve only, the independently generated
western ensemble and modeled tower lifecycle.

```sh
python3 tools/metro/export_dev_water_layer.py SOURCE.zip 8 3
python3 tools/metro/test_dev_water_layer.py SOURCE.zip
python3 tools/metro/export_dev_service_sleeve.py SOURCE.zip TOWER-HISTORY.json WEST-ENSEMBLE.json
python3 tools/metro/test_dev_service_sleeve.py SOURCE.zip TOWER-HISTORY.json WEST-ENSEMBLE.json
```

Generate WEST-ENSEMBLE.json with `export_dev_heavy_ensemble.py` from
`d5f44b04`, the exact original native western assignment TSV and the original
AGC2 source index (954d2031…). Generate TOWER-HISTORY.json with
`export_dev_site_lifecycle.py` from `f1e57d42`, the same ZIP/TSV, the *new*
ensemble source index (188ddfbb…) and
`--parcel 6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f`.

Water chunk vertices are `[x_numerator_string,z_numerator_string,denominator,y_cm]`
and each face is `[i,j,k,source_kind]`, wound up in XYZ. This is clipped
standing water, not an arbitrary blue plane. The parcel starting coordinate
owns its downhill channel record, including boundary-crossing edges. Those
records lack actual cross-section/channel meshes; the exporter does not
invent them. Existing dry-only physics admission is unchanged.

The sleeve is a 7.5 m sealed, source-bound design beneath the actual 8 m shared
street. It fits within the documented roadway envelope; legal right-of-way,
loads, excavation, ground geology, utility conflicts and building access
are not admitted. No connection to a building, heat supply, basement, game
collision or terrain excavation is inferred. Separately versioned geometry
can inform later planning, but must not be made player-accessible by merely
adding these triangles to the renderer. Canonical 004 remains unchanged.
