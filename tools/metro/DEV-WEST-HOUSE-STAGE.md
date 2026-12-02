# West interior coverage: two independently staged native lots

These new stages complement, not replace or rename, the existing 08da
HEN3 building. They bind the exactly generated broader **b481** (separate
WC) and deeper **736c** (independent pantry and separate WC) to actual
west C1 natural terrain and their own original source shells.

- b481 room choices: first upper floor kitchen and separate WC. Each
  has 54 source-bound waypoints after joining actual street, stoop, open
  entrance, shared landing and the original staircase. Whole stage terrain
  is original C1 chunk (-11,5); upper landing is 77243 cm.
- 736c room choices: first upper floor pantry and kitchen; 52 source
  waypoints to each. Whole stage uses original C1 chunk (-10,5);
  upper landing is 77026 cm.
- Both admit geometry with a 60cm-wide body envelope and 205cm clearance;
  native path samples agree with existing C1 grades within 2cm. Closed
  exterior and closed target room leaf controls intersect the exact route
  separately. These are geometric tests, not a native/WASM/browser claim.

Keep original baseline draw mesh and all original parts except exactly four
listed legacy deck **collider** records per lot; replace them with the
authored physical open-core deck mesh+collision and stage selected leaf
mesh/solid pairs. Match house, base, source decision and C1 hashes in the
output. Test each positive path against all-open states; test exterior
closed using same prefix with only the entrance leaf switched. For second
negative keep it open and switch only the target room leaf. Do not use
08da source, geometry, transform or terminal pose as a fallback.
A top-floor centerline or side seam beyond these exact stairs is not
automatically an A07 route pass.

    python3 tools/metro/export_dev_west_house_stage.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json dev-terrain.json
    python3 tools/metro/test_dev_west_house_stage.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json dev-terrain.json

The first three source inputs match [historical-house generation](DEV-HISTORIC-HOUSES.md).
The original west DEV-C1 carrier `dev-terrain.json` raw SHA is
`67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c`.
Stage metadata no-LF raw SHA is
`8ccb891ef3475d379727f7e53ba2c694fd06a7d31a5b605320df5ecc75a35466`.
Source isolated. No published builds, runtime edits or coverage claims for
all houses.
