# Western one-world coexistence / transition fixture, DEV geometry only

Run `python3 -B tools/metro/test_audit_dev_one_world.py WEST_PORTABLE_ROOT HISTORIC_FRONT_ROOT HILLSIDE_PORTABLE_ZIP`.
Inputs are extracted verified AGC4/AGD5-shared west `STRATA-AGC4-local-dev`
root, verified HEN3 `historic-front` root, and
`STRATA-AGC4-plus-hillside.zip`. The audit reads unchanged producer
inputs and regenerates exact HEN3 and HCL1 records in memory. Main,
official 004, AGD5/HEN3/HCL1 packets, and release modes are not edited.

- **One location/context:** planning context `93a79fb3…`, inherited C1
  source `c6328443…`, eight common exact tiles. These are development
  identities, not 004.
- **Occupancy:** the HEN3 base is exactly the same AGC3/AGD5 parcel
  `08da54c5…`, not a second shell. Remove only its two pinned old decks,
  add its existing 112 static solids and one leaf for each of 16 doors.
  The 36 other ground/exterior records are retained. HCL1
  `dd635642…` is not among the 37; its exact cut does not overlap
  unrelated architecture or the exact rendered western pavement,
  and original cut target `(-9,5)` must be replaced once, not stacked.
  Both state shapes of each HEN3 door were checked against other parcels,
  not simultaneous internal use.
- **Same walking space:** From actual western pavement at
  XZ `(-100000,49062.5)`, go 9.375m on surveyed natural ground to the
  authored junction, then 12.49m to the HEN3 street witness. HEN3 to HCL1
  is 12 exact authored-edge IDs. The raw centerline is ~285.35m but
  touches z=60000, outside a 1.2m player envelope. A 1m inward offset,
  still inside the same authored widths, gives the accepted **283.36m
  dry geometric witness**. This is not a claim that full pavement is
  rendered. The 185.34m alternate has one explicit 50m unpaved gap, not
  a fabricated road. All signed coordinates, C1 center heights and
  authored edges are in `west-one-world-preflight.json`.

Still required: runtime transactional coexistence including AGD5 door
states, A07 collision and GPU admission of that exact co-window, compact
near sets (A10 reports 3516 mid prisms +126 HEN3 already exceeds 3600
before HCL1), actual player exit from HEN3 and entry into HCL1 in a
single controller world, browser replay without teleport or duplicate
surfaces. The asset audit alone is not player traversal acceptance.
