# Western block coverage (generated, not an active-package audit)

```
python3 -B tools/metro/export_dev_west_block_coverage.py source47.zip assignments.tsv agc2-cluster-index.json agc3-ensemble-index.json HISTORIC_SOURCE_METRO
python3 -B tools/metro/test_dev_west_block_coverage.py source47.zip assignments.tsv agc2-cluster-index.json agc3-ensemble-index.json HISTORIC_SOURCE_METRO
```

HISTORIC_SOURCE_METRO is the exact read-only historic-front/source/metro
folder from the HEN3 source distribution. Its original authored generator
is pinned, and each actual layout is independently checked. Add
`--facade-parcel FULL_ID` for one on-demand, visual-only 3D overlay.
No installed browser files, old geometry, train/road/physics, doors,
or original world edits.

The exact `west-block-coverage.json` manifest has a 37-record table,
five modeled interior IDs (four residential, one public), and the
32 explicit **cold-shell** IDs. Separate exact traversal evidence:
08da street → upper kitchen (HEN3); 6fed stair core and selected
apartment interactions (AGD5 / A07, not every room or leaf);
4222 native/WASM street → lower and upper civic halls (no housing
or browser interaction claim). The [separate historic stage](https://github.com/Vasysik/strata/blob/3b5974800fb1559f61171651d9ad7953a828160e/tools/metro/DEV-WEST-HOUSE-STAGE.md)
documents b481 and 736c geometry witnesses; it is not controller/browser
admission. Actuated doors versus typed variants, natural approach versus
walked routes, architecture versus record of occupancy, and active
package inclusion are explicitly different columns. Native allocation
epochs do not prove historical construction or occupancy.

Three distinct verified visual candidates:
- 08da – 3 storeys, 29 windows, exact original relief unchanged.
- b481 – 5 storeys, 49 windows, shallow 7.73m plan, cool worn trim.
- 736c – 5 storeys, 49 windows, deep 9.80m plan, warm worn trim.

Actual apertures and doors come from the original prism geometry.
The exterior difference uses true visual sills, reveal geometry and
clearance-proved porches; material wear variants follow measured
proportions, not a per-window catalogue, and are not documented
civil dates or paint requirements. No new facade is marked admitted
to the installed A10 player. The test refuses to fabricate a safe
relief request for any cold shell without clearance input.

Manifest canonical no-LF SHA `1e8ac43d953737bb572f016aca65521f5561335c663a07864a24079fee3d66f6`.
