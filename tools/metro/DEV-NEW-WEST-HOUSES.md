# Two additional source-native west housing interiors

This source increment **does not change** original HEN3, AGW2, the separately
authored interior/facade finish packets, collision runtime, or prior releases.
It consumes the original #47 archive, west assignments and legacy cohort
index as in [historic-house source generator](DEV-HISTORIC-HOUSES.md).
Actual parcel frontages and shell identities match City's [selection ledger
e7c99a4c](https://github.com/Vasysik/strata/commit/e7c99a4c157fa290da0cb042b42a604fe4b0e24c).

| Parcel | Authored assignment / floor example | Source-bound plan |
| --- | --- | --- |
| `43bd92c4…` | epoch 1, raw +12, 3 floors | One living unit with a daylight sleeping alcove, privacy screen at 145cm, a physical 140cm interior passage and a real combined wet room. Retires the false second hall door with a same-profile nonbearing fill. Moves bed deeper so 60cm body can move through portal with ±20cm geometric steering margin. |
| `69e4affc…` | epoch 2, raw +40, 5 floors | Family two-room dwelling, original separate WC, a 145cm recessed enamel bath and a separate recessed 56cm laundry basin within the true wet stack. Dedicated service routes and preserved kitchen/daylight. |

The corpus distinguishes fictional epochs/assignment capacities from
authorized historical programs, actual occupancy, or civil-date compliance.
Both always use their own actual outer visual shell and supported source
approaches; only the authenticated legacy intermediate deck collision hashes
may be removed to stage the modeled switchback opening. No source facade,
roof, terrain, structural bearings or original doors were moved. The new
nonbearing interior scoped change is represented by matching mesh/solid rows.
No new artificial egress, view of unrelated lots, new window damage or
plumbing connection is claimed.

Use each house's `source_program_revision.qa_paths` for the complete actual
street/stoop/front/lobby/stairs/upper room sequence. The first upper floor is
280cm above each ground vestibule. Each path was independently checked for
real footing, 60cm×205cm geometric clearance, and separate closed exterior
and interior room leaf witnesses. Choose only the checked named leaf state
on that negative test. The alcove has no hall door; use actual `01-living`
as the inner closure. Preserve the physical base and original C1 region
(-10,5); no pose has been controller/browser-verified by this source stage.

    python3 tools/metro/export_dev_new_west_houses.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json
    python3 tools/metro/test_dev_new_west_houses.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json

Exact raw no-LF parent: `a0cfbcc8b19a9982e9096292bc2cbb8f12402bbc6b0764f40041452b279ebdca`.
Individual no-LF actual house output: `43bd` `cf9622f9b3c031dac27eafbcbba38295dc633e42564927e66cf66c42a5e806f5`;
`69e4` `84b9e898445bd5bbc275f447b51ffa0de058308606b7ab5d5ab9d673696756a2`.
