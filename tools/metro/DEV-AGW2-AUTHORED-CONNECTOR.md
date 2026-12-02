# AGW2 authored route fixture (geometry only)

`python3 -B tools/metro/export_dev_agw2_authored_connector.py source47.zip assignments.tsv agc2-cluster-index.json agc3-ensemble-index.json dev-terrain.json west-one-world-preflight.json HISTORIC_SOURCE_METRO`

Actual original 37 parcel shapes and both exposed door states for the three
exact historic houses were tested. The 1.20m dry swept strip remains within
the width of each actual original road and C1 coverage. Same HCL cut mask,
no new geometry. All historic entries remain separate from this street
witness; their room routes must be verified by the exact player.

Order and distances: 08da to b481 **50.01m**, b481 to 736c **150.00m**,
736c to HCL1 **383.35m**. The last leg necessarily detours on authored
roads. The apparent gap between (-97500,57500) and (-100000,57500) is
unauthored 25m; do not promote it to a road. z59900 retains the entire
north walkway footprint inside the original C1 window.

Candidate overlapping poses (XYZ convention is not used by the fixture:
these are X,Z,Y centimeters):
* B→A/A→B: (-101000,52500,76817), 10m overlap margin.
* B→C at 736 route: (-97500,52500,153481/2), 5m margin.
* C→B at return: (-97500,50000,153485/2), 5m margin.
* North B→C: (-97500,59900,383973/5), C→D: (-90500,59900,76827),
  1m north edge margin each. Positive margins already include z bounds.

Required **geometric** original C1 coverage by band: A x tile -11; B -11
and -10; C -10; D -10,-9,-8 (each z tiles 4,5). Any packet that ever
includes (-9,5) must atomically keep the exact HCL replacement, not
show the original tile and overlay together. A07 transactional near-set
contents, prism budgets, collision and no-teleport motions are deliberately
not certified by this fixture. C1 origin and exact signed support remain
unchanged. No Windows host/deployment or installed package change.

Fixture canonical SHA (no LF):
`deb92bef0c3562886fd14aba21af3453e0f1e7ab6de2b16a5671fc82ea593225`.
