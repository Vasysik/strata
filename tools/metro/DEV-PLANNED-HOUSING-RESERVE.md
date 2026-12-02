# Opt-in successor planned housing reserves (not land assignments)

`python3 -B tools/metro/export_dev_planned_housing_reserve.py #47.zip native-assignments.tsv RX RZ --reserve-parent`

`python3 -B tools/metro/test_dev_planned_housing_reserve.py #47.zip west.tsv east.tsv`

This separate source-bound planner pass does not alter the hard-coded
`Planner::lot` baseline, #47, native original histories, or official 004.
It searches unused adjacent land only for the modeled two-bank housing
profile, under observed native epoch/demand, authentic connected 8m
frontage, conservative full-width source road buffers, all authored lots
and approach reservations, and exact dry A03 support. It may decline any
request. The numbers are for this one new game profile, not historical
SNiP dimensions or universal heuristics.

On real #47 inputs: 3 provisional geometry candidates (2 eastern, 1
western); occupied/road/wet/unmet/epoch/data reasons stay typed. This
tests a *not-yet-applied alternative initial design on the same host*
rather than merging parcels or adding population, ownership or
structures. Utilities are missing from this ledger: no authority to
remove them, clear them or claim real construction; independent
survey/validation and A05 planning required. Do not layer the existing
host over a future replacement.

Primary A05 atom `east-99c-planned-housing-reserve.json`:
no-LF SHA `d6d6d75896fdf016ba3468e3c12428f25fe709ddfaf66b8225da13efe78f0e83`,
parent ID `3cb4a0f0e1bc12f1bb1b5ace61d90ca47f79601ac62f3825d53ab7e686e52e04`.
Existing east 99c native epoch 3/108 raw and total unmet 1676. Reserve
35×15m, +255m² unallocated surrounding land, two 17.5×14m envelopes
and exact frontage coordinates; the 100cm front strip is left between
ingress and proposed façade. Exact reserve is within full dry DEV C1
[5,3], carrier content `35680e1c…`, not a new WorldId.

Western alternative ccb110a4… has reserve XZ rectangle
[-70650,-67150]×[47500,49000]cm, 35×15m with equivalent two buildable
envelopes. Its east bound goes 28.5m past active western X=-70000 limit;
entry midpoint is ~186m straight-line from existing HCL1 street anchor,
not a mapped or walkable route. It needs C1 (-7,4) in addition to
(-8,4); their new local carrier proof is `4c9623ae…`, unchanged source
and no current AGW1 integration. The second eastern option remains dry
on its own geometry but cannot use the broad [6,1]–[7,2] full-chunk
C1 carrier because a nearby native half-open boundary is wet.
