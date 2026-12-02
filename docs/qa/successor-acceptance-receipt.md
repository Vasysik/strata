# Successor acceptance receipt

A producer gate and a product gate are separate. Passing a planning archive check or the preview.4 launch/keyboard route cannot pass the successor product gate. Mark each gate PASS, FAIL, BLOCKED or NOT RUN; missing receipts cannot pass. Record measurements before choosing a cutoff; proposed numerical targets are not owner requirements.

## Reproducible planning check

```sh
python3 tools/qa/successor-planning-audit.py --self-test
python3 tools/qa/successor-planning-audit.py PATH_TO_ZIP --sha256 EXPECTED_ZIP_SHA256
```

Counterexample: [#47 e28a8564, artifact 15641783493](https://github.com/Vasysik/strata/actions/runs/46948328207/artifacts/15641783493), ZIP SHA-256 `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`. All 1,707 local streets are straight two-point segments; segment directions are 0° (508), 45° (272), 90° (687), 135° (240). Length-weighted modulo 45° coherence is 1.0; this is a shared exact grid even though 512 streets are diagonal. 1,244 parcels, zero generated buildings, zero physically accepted transport. The two road proposals and nine checked trunk bends are not streets or constructed roads. The nature sample grid is not proof of street-scale playable relief.

The checker verifies ZIP digests, tracked member hashes, TSV count consistency, local street structure and planning-scale terrain distributions. Straight/angle measurements describe this export; don't manufacture jitter to improve them. Orthogonal historic neighborhoods and flat geography can be legitimate.

## Receipt to complete for each exact candidate

**Identity:** commit ___; package and manifest SHA-256 ___; context ID, genesis/004 and producer artifact IDs ___; runner, browser/version, GPU, cache state and device ___; test scripts/commands ___.

**Planning scope:** source region/hash and audit command ___; local street vertices/bearings/curves by epoch/district ___; proposed vs installed transport ___; repeated normalized district motifs and edge continuity ___.

**Runtime source binding:** preregister coordinates beyond the prepacked scene and visit from empty cache ___; record actual parcel, cause, era, function, plan/mesh/collider hashes ___; paired source/demand mutation and expected targeted change ___; static catalog negative control ___.

**Street-scale terrain:** sample actual rendered and collision ground every 1–2 m along dense-core/slope/waterfront/fringe walks; report local 25–100 m relief, grade, residual after removing best-fit plane, near-flat distance and source/engineered/runtime agreement ___; fake raised-flat-platform negative control ___.

**Physical density:** for preregistered dense-core windows, report built-footprint coverage, active and inactive frontage, floors/area and pedestrian connected component ___; report control natural/rural zone separately. Parcels and estimated population do not count as occupied geometry.

**Layered adjacency:** list overlap surfaces and vertical interval/clearance, supports, stairs/ramps/portals and navigable graph edges ___; ground-to-other-level-to-ground traversal and traces ___; floating platform and false overpass transfer negative controls ___.

**Visual walk:** lock camera height/FOV, browser resolution, route start and intended signs of use before testing. Capture continuous eye-level video plus matching screenshots at slope, panel courtyard, functional public/industrial site, service ruin and layered transit ___; score historical function, post-USSR forms, street continuity/material age, intentional barriers and cause-linked decay independently ___.

**Browser launch / short route:** for each Chromium and Firefox, same package bytes and intended /strata/city/ entry path; Play, motion, audio, atlas pause/resume, interactions, two-note reload if supported, exact route duration, screenshot/log/artifact links ___.

**Separate long soak:** for each browser record 30 minutes of actual continued play if that is the claimed gate, distance and region crossings, maximum frame gap and other frame statistics, stall categories, exclusions, recovery/teleports and resource use with evidence ___; distinguish moving soak from full-world coverage. Separately record 004 regression and publish/deploy status ___.

**Final verdict:** planning ___; short browser ___; soak ___; product ___; publication ___; first blocker/owner ___.
