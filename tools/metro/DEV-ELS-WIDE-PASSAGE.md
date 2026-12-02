# ELS wide C-entrance passage successor

This isolated successor fixes a real steering bottleneck in the verified
two-section housing geometry, not an undersized dwelling or physics capsule.
Parent exact no-LF raw:
`5bf20b20727f7c1dbbd63120b43ce93633d886c5afdcd0a3d1a13d2510aff0b7`.
Successor exact no-LF raw:
`2e0b36e3a85dabed89ccc2b87db5c4982112acbc9759e9b17c59238d227a029a`.

The old open inward leaf projected to world Z=34537 cm, only 63 cm from
the opposite nonbearing partition at Z=34600 cm. A 60cm body had only 3cm
of total centerline range at that cross section. The revised C-unit
leaf folds 180° along the inside face on an offset hinge and now ends at
Z=34455 cm: 145 cm clear, 85 cm of permissible body-center range, centered
at Z=34528. A conservative route sweep verified the chosen right-angle hall
paths with independent ±25 cm centerline offsets, for all C room routes
on all ten levels across the two sections. Every unchanged closed C entry
still blocks physical passage. The optimal open clearance does not mean
a standing body fits through every moment of the door's rotation.

Exactly ten open leaf payloads change, each reusing the original closed
size/material/mesh topology and stable door ID. All closed poses, exterior
mesh and doors, bearings, original joint, windows, stair routes, and A/B
paths are identical. Only C entrance-hall centerpoints are adjusted.
New leaf geometry and same-material appearance travel together. The
whole rotation's conservative sweep is recorded for a future player
occupation check. Dynamic door control, browser/GPU route acceptance and
full-controller physics are **not** claimed from geometric tests.
The original ELS1 proof and release package remain unchanged.

    python3 tools/metro/export_dev_els_clear_passage.py source47.zip lot-assignments-east-0_0.tsv tools/metro/east-99c-planned-housing-reserve.json
    python3 tools/metro/test_dev_els_clear_passage.py source47.zip lot-assignments-east-0_0.tsv tools/metro/east-99c-planned-housing-reserve.json

QA compare the original 36dc7e6a result with ordinary precision on the
successor's unchanged street and stair prefix, then use
`sections[1].apartment_routes[1]['C/living']`. The current proof also
checks kitchen, bath and both bedroom routes, rather than only the original
demonstration target. Use a fixed selected leaf state matching the new pin.
