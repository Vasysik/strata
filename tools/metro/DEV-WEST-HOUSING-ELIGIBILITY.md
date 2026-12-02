# Read-only western housing eligibility

`python3 -B tools/metro/export_dev_west_housing_eligibility.py source47.zip assignments.tsv agc2-cluster-index.json agc3-ensemble-index.json west-block-coverage.json dev-terrain.json agw2-authored-connector.json`

The matching `test_dev_west_housing_eligibility.py` takes the same exact
inputs. All 29 remaining housing shells are regenerated and checked against
the original exact 37 roster. No public/workshop reuse of the residential
range: 19 rectangular study candidates, 7 angled cases needing their own
frame solution, 3 with distinct support/entry blockers. These are geometric
eligibility results, not interior output or route admission.

The selected compact three-storey 43bd92c4 and shallow five-storey
69e4affc sit on consecutive exact source roads on the AGW2 branch into 736c.
Both exact native 120cm ground strips are dry/in inherited C1 [-10,5],
with real original aperture/sill data. Assignments 12 and 40 are raw
units and native epochs 1 and 2, not observed occupants or calendar dates.
Exact walls must not be relocated; A05 needs purpose-fit layout, stair
core, apron and validated doors and routes.

[Canonical no-LF report] `west-housing-eligibility.json` SHA
`3ec21eec5811ee09426bd71e03440da5ea9a7e6f9c641f1a9ab263209ade8fe8`.
No geometry, public player, current source, 004, or release changed.
