# A10 — offline exploration experiment

Status: candidate only; P8-01/02/03/04/06/10/11, P5-12 partial; P1-15 UI spike. None accepted. Base 02e31188172d7fb1af539fd6bc54946d884bf319. Original code and procedural audio, no external assets, no dependencies. Repository license remains owner decision.

## Run
From repository root:
```sh
node experiments/agent-10/test.mjs
node --check experiments/agent-10/app.mjs
node --check experiments/agent-10/audio.mjs
python3 -m http.server 8080
```
Open http://localhost:8080/experiments/agent-10/ in a browser. Enter without account. Press D ten times, then S six times (or use directional buttons). The three sites are revealed only on arrival; the note form stores a marker at the current position. Opt in to queue a draft, refresh and enter again, inspect pending count, export JSON. Escape or focus loss pauses; resume explicitly. Sound only starts after a user click; switch off to mute. Test high contrast, remapped keys, keyboard tab and touch. The grid is a 2D fixture adapter, not A02's renderer or A07's controller. History is an invented causal fixture, not A04 output.

## Evidence
The exact model and test functions were executed in a V8 tool isolate: 52 assertions, including 32 deterministic randomized walks of 200 steps each. Node CLI, browser, screenshot, sound and CI were not executed here. A11: please run Node checks and Chromium/Firefox E2E route, keyboard/touch, focus loss, export, storage disabled/corrupt, safe literal rendering of HTML notes, contrast and audio permission checks; capture real screenshots. No visual or auditory acceptance claims.

## Limitations and integration
LocalStorage is a temporary single-tab store; no cross-tab merge, account, signing, transport or replicated state. Shared notes are unsigned drafts (pending forever); local notes are private and not queued. Invalid saves are preserved rather than silently overwritten; export session to recover manually. Never import fixture IDs as production IDs. A04 supplies HistoryGraph with stable IDs and causal events; A07 supplies validated pose, surface contacts and camera/FOV; A02 supplies rendering and visibility; A01 exports Rust/WASM gameplay state; A09 supplies IndexedDB signed outbox and verified replica acknowledgements; A08 connection state. Replace model, not the renderer. FOV, pointer lock, continuous movement, spatial occlusion/reverb, actual 3D atlas, and cooperative discovery remain open. Audio approximates distance attenuation/stereo pan and indoor/exterior gain, not real geometry. The reduced-motion setting has no animated content to suppress. Accessibility not audited. Rollback: discard experiment branch, no production or prototype migration. Next: contract review, A11 E2E, replace fixture with integrated pose/history and signed outbox.

## Iteration 2: playable legacy 3D composition (not S1)

C1 logical interfaces reviewed and ACK posted in #22. Existing 2D fixture and tests retained.
Current A02 camera is an orbit and its facade is solid; A07 controller uses different collision geometry;
A04 fixture coordinates cannot legitimately be joined to the legacy city. A08/A09 C1 browser bridge not available
at reviewed heads. This experiment therefore stages the **existing prototype engine** with a pinned Git blob
and replaces only the browser input, pause, quality/FOV hooks and old networking glue in the staged copy.
No renderer, terrain, collider or network implementation is duplicated in git. No changes to prototype/main.
The legacy terrain JS fallback remains explicit; Rust height WASM is copied if present, not claimed when absent.

From repository root, with Node 22:

```sh
node experiments/agent-10/test.mjs
node experiments/agent-10/preview-test.mjs
node --check experiments/agent-10/preview.mjs
node --check experiments/agent-10/audio.mjs
node experiments/agent-10/stage-3d.mjs /tmp/strata-a10-3d
python3 -m http.server 8080 --directory /tmp/strata-a10-3d
```

Open http://localhost:8080/. Build destination must be a **new directory**. All asset URLs relative, static HTTPS
compatible; A11/HQ may include reviewed output in Pages under /experiments/a10/ (not deployed by A10).
To include existing compiled prototype height core, run the established `sh prototype/build-wasm.sh` first.
Optional third argument to staging: path to a compatible actual A04 JSON export.
Default archive is a presentation-only projection of all 27 events / six eras from A04's CI artifact 15533248231,
PR #13 @ ccb8ffa5f021a6d82226cf12fa5c37c69d3598a0, run 46730327371; source graph SHA256
62413771e9501bfc1fce1b3469d72d499826819f3821063940eef2e21f3d9e79.
It is an **unbound archive**, not the generated history of the displayed legacy city.
Original CI reported graph export and native tests pass, fmt/clippy fail. Projection contains legacy fixture IDs
and is not C1 canonical data.

Playable route: enter, walk around the streets with WASD/mouse, M opens the visited-cell atlas (actual engine pose,
48 m grid), N opens journal, add a note at current location, export or refresh to verify local persistence.
Esc/pointer-lock loss/blur pauses; settings include pixel resolution, FOV, volume, contrast, remapped movement.
Tap/drag controls on touch; audio explicitly opt-in. Exterior wind/rain and approximate concrete footsteps only.
No material contact, interior acoustics, traversable interiors or place-bound discoveries yet. Rain is an atmospheric
layer, not a simulated weather state. Notes use separate legacy namespace; never promote them to signed C1 events.
Offline only: no old P2P, no BroadcastChannel, no STUN, no fake replica or online count. No remote writes.

Browser verification recipe (Playwright installed):

```sh
python3 experiments/agent-10/preview-smoke.py /tmp/strata-a10-3d /tmp/strata-a10-evidence --browser chromium
python3 experiments/agent-10/preview-smoke.py /tmp/strata-a10-3d /tmp/strata-a10-firefox --browser firefox
```

Real screenshot/trace outputs: menu.png, street.png, journal.png, trace.zip, result.json, notebook.json.
Checks include real movement, actual atlas, HTML note safety, reload/export, settings persistence, synthetic blur pause,
offline request inspection and corrupt storage preservation. Browser tests authored, execution still required.
Current evidence: 18 new model assertions in V8; pinned engine staging transform executed on actual fetched source,
parsed successfully and removed legacy RTC/BroadcastChannel references; 27 actual A04 archived events validated in V8.
Node CLI and browser execution pending for new SHA. Prior A10 job on old SHA 947268bced5d4a3b52e02a2e42580093bc0dd78f
passed in run 46730327371, artifact 15534265198; that is not proof of the new preview.
Next S1 gate: replace staged legacy port with A02 shared MeshBatch + A07 matching collider/pose from A05/A03,
bind actual A04 parcel history, route discovery at real portals, A09 signed local outbox and A08 authenticated state.
Keep all backlog acceptance open. Rollback: discard this isolated experiment.

## Iteration 3: actual offline S1 composition (candidate, not accepted)

Legacy smoke is confirmed by A11 run 46737609755 job 142965652595, exact subject
7a5521580a9bd46827551979e8a97fdab707c2a1, artifact 15535019624.
Chromium WebGL2 walked 10.96 m; Firefox CPU fallback walked 10.88 m; both loaded legacy Rust/WASM
height, had zero page errors/external requests and passed notebook/settings/reload checks.
The focus-loss check uses a synthetic blur. These screenshots are legacy evidence only.
Legacy development is frozen; keep the original prototype as a separate fallback.

The S1 candidate uses A01 record decoding and manifest commitments, the actual A02 renderer/atlas
and A07 controller WASM, A03 terrain, A05 building/colliders/portals and route plan,
A04 canonical parcel/history and A06 acoustic metadata. No replacement scene, generator, renderer,
physics or wire codec. The route tracker requires actual room membership in A05 bounds in addition
to A07 proximity events; recovery or event loss invalidates the run. The UI requires street, entry,
stairs, room, discovery, note, reverse portals and return within 150 cm of actual spawn.
Notes remain explicitly unsigned local drafts until A09 is integrated; A08 is not connected.
FOV is fixed at 60 degrees pending A02 API. WebGL2 is selected explicitly for this candidate.
The audio is procedural with A06 material/room hints, not measured acoustics.

Run model/input/tracker tests from the checkout:
```sh
node experiments/agent-10/s1-test.mjs
node experiments/agent-10/s1-input-test.mjs
node experiments/agent-10/s1-route-tracker-test.mjs
node --check experiments/agent-10/runtime.mjs
node --check experiments/agent-10/s1-app.mjs
node --check experiments/agent-10/stage-s1.mjs
```
Observed locally: 27 + 14 + 11 assertions passed in V8 on fetched source (module syntax stripped
for test execution). Actual Node CLI and S1 browser not executed here.

Build the projector against the same staged A01 workspace that produced the artifacts; do not
substitute other revisions. Example with absolute ASSEMBLED and T paths and an empty T:
```sh
cargo +1.85.1 build --locked --release --manifest-path "$ASSEMBLED/Cargo.toml" --target-dir "$T" -p strata-core -p strata-math -p strata-world
rustup run 1.85.1 rustc --edition=2021 -L "dependency=$T/release/deps" \
  --extern "strata_core=$T/release/libstrata_core.rlib" \
  --extern "strata_math=$T/release/libstrata_math.rlib" \
  --extern "strata_world=$T/release/libstrata_world.rlib" \
  experiments/agent-10/s1-project.rs -o "$T/s1-project"
python3 experiments/agent-10/prepare-s1.py MANIFEST GENERATOR PARAMS A02_RENDER_DIR A05_BUILDING_DIR \
  A04_PARCEL_RECORD A04_HISTORY_RECORD A04_HISTORY_JSON A04_HANDOFF_JSON A06_MATERIALS_DIR \
  "$T/s1-project" A07_SCENE_MJS A07_WASM PRODUCERS_JSON /tmp/a10-s1-producer
node experiments/agent-10/stage-s1.mjs /tmp/a10-s1-producer /tmp/a10-s1-pages
python3 -m http.server 8080 --directory /tmp/a10-s1-pages
```
PRODUCERS_JSON is the A11-approved object mapping A01..A07 to immutable full commit SHAs.
A02_RENDER_DIR is output of A02's own stage script with actual records/material atlas.
Use A04 selected-region graph record, not another region or fixture. A05 route CSV must contain
road-apartment/apartment-road and the canonical portal graph must match both directions.
No successful publication if any required input is missing or disagrees. Both destination
directories must be new. Output includes original prototype under /legacy/ (relative to package),
plus build.json marked s1-offline-candidate and pending-browser-CI. HQ/A11 own final Pages wiring.
No automatic fallback from a broken S1 that could misrepresent success.

Browser route test:
```sh
python3 experiments/agent-10/s1-smoke.py /tmp/a10-s1-pages ROUTE_INPUTS_JSON /tmp/a10-s1-evidence --browser chromium
```
The route inputs must be derived/tested on the actual assembled route, not a synthetic crossing
script; see s1-smoke.py for schema. Evidence requires phase 10, ascent, actual movement, note
reload/export and zero remote requests. QA observer is read-only. Projector compilation, actual
producer staging and browser roundtrip still require A11; no S1 screenshot or acceptance yet.
Prior staged run 46737609937 artifact 15537155454: manifest/build passed but history CLI omitted
OUTPUT_DIR, history tests also failed, parcel and downstream browser gates blocked. New A11
run 46739315832 failed (artifact 15535089922): 13 source-review mismatches, missing mandatory
crates/strata-core/Cargo.toml manifest input, A05 E0063 missing chunk in A07 TerrainTile initializer.
No official manifest, history, building route or browser package produced on those pins. Next: compile projector
on exact staged pins, generate validated producer artifacts, package and execute actual route.

## Iteration 5 — S1 stabilization, legacy frozen

The verified legacy package is immutable: run 46737609755 / artifact 15535019624,
subject SHA 7a5521580a9bd46827551979e8a97fdab707c2a1. Extract only its legacy-site/
directory. stage-s1.mjs verifies every allowlisted legacy file against the eight exact
SHA256 values measured from that downloaded archive. No rebuild or promotion as S1.

Use the earlier projector/prepare commands with current A01–A07 approved staged pins.
The A05 route now has street, entry, stairs, apartment, return phases; compare both
route-plan.csv and route.json, and compare actual A05 physics-scene.json geometry,
colliders, portals and tile data with the A01-decoded projection. A02 may supply additional
actual surrounding tiles; every A05 native tile must match byte-derived data. Only the
canonical selected-region history closure is presented as discovery. Runtime imports
A02 camera.mjs, checks both manifest copies and exact generator.txt/params.txt commitments.
A09 excluded: snapshot 76a8e77c job 142974926477 failed --locked (new head unverified).
No signed saving or network claim.

```sh
node experiments/agent-10/stage-s1.mjs /tmp/a10-s1-producer /tmp/a10-s1-pages /tmp/frozen-artifact/legacy-site
python3 experiments/agent-10/s1-smoke.py /tmp/a10-s1-pages auto /tmp/a10-chromium --browser chromium
python3 experiments/agent-10/s1-smoke.py /tmp/a10-s1-pages auto /tmp/a10-firefox --browser firefox
```

auto reads the actual A05 checkpoints, observes only read-only A07 state, and uses real
Playwright keyboard events (no pose setters or injected simulation steps). F opens the
existing discovery affordance under pointer lock; no additional gameplay systems.
The strict gate needs room discovery, physical roundtrip, note export/reload, no recovery
or dropped events, no remote requests or page errors. Produces screenshots and sampled
browser trace (not per-physics-tick; A07 native/WASM trace is separate); failed runs retain
last-state/partial trace. Auto input timing and real portal traversal still unverified.
WebGL2, fixed FOV 60, unsigned local draft remain explicit limitations.

Exact fetched current JS unit functions: V8 27+14+11 assertions PASS; syntax parse PASS
(with module import/export adaptation, not a browser run). Old isolated A10 job
142974926383 green on 93bfc8f5, A02 job 142974926318 green on 8362157.
Baseline run 46741914353 passed on intermediate 404c3169, does not cover S1.
A11 run 46741907843 pins intermediate A10 6503e4b; it is not acceptance of final head.
A11 must refresh final pins, add verified legacy directory to stage invocation,
and replace blocked browser-route gates with the real auto route tests.
No integrated screenshots, successful package or S1 acceptance claimed until real CI.

## Iteration 6 — staging only, upstream blocked

Main 33883be60f337099d0b959eb012d500f0ddf82a8 includes owner-merged #14 and #16.
A00 003-review ff932535 is not a complete generator closure or executable candidate.
A11 staged 002 run 46742877026 / artifact 15538967571: actual projector compilation
PASS (A10 pin 6503e4b); A07 WASM PASS; source-review FAIL 75 mismatches, missing
architecture/decay producer roles, terrain/history absent from workspace membership.
Official manifest, parcel, actual terrain, building/materials and all browser gates
blocked. No S1 package, screenshots or route accepted.

Corrected the previous subset comparison: A02/A05/A07 must now have EXACT identical
TerrainTile DTOs, chunk->source hash catalog and same-world native plan hash; no extra
surrounding render tiles. A04 engineered sample subset checked against that exact set.
A02 receipt must cover every consumed asset; final stage independently checks catalog
against both packaged renderer and physics metadata. Browser rejects empty draw/mesh
output. Renderer getStats.sourceHashes and GPU byte counters remain diagnostics, not
independent per-batch GPU upload proof; A02/A11 need actual upload evidence. Existing
A02 stage_s1.py 8362157 expands its mandatory terrain set; successor A02 staging must
use A05/A07 exact tile set, not weaken A10 equality to make a run green.

```sh
cd experiments/agent-10
python3 -m unittest -v test_s1_provenance
```

Actual local Python 12/12 passed; Git blob equality confirmed for s1_provenance.py
19ca5986b6ac8b2f57c2bc951c22db9be919458e and test_s1_provenance.py
d300105543fdbff2f73444f39d242d1968b9c95f. Synthetic DTOs only for these rejection tests,
never runtime fixtures. Modified JS runtime/stage syntax parsed in V8 (not full Node/browser).
Downloaded A07 artifact 15538382020 exact f8aee56: scene.mjs SHA256
a121c95370c83022b6c6235b7f143c754d777ea270cd96a5db04f0e3529db765 and WASM
634d084897a911de10891170acc11ea64682d01c613bae51dbf93c41d86215d5; local Node
scene-smoke.mjs against those exact bytes PASS synthetic ABI-only, tick 120,
recoveries 0. Frozen legacy artifact 15535019624 all eight hashes rechecked.
A09 last verified matrix pin 92636db has 12 native tests green but strict fmt failed;
current dc2267a has no observed actual browser/WASM signed outbox acceptance. Disabled.

A11: use exact successor pins, run the Python regression test, compile projector
against reviewed A01 workspace. After official manifest/parcel and matched artifacts,
use the existing three-argument stage-s1.mjs and s1-smoke.py SITE auto OUT
--browser chromium/firefox; retain full input/pose evidence and notebook on success,
partial trace on failure. Keep public root untouched; only owner-approved accepted
same-artifact package may be deployed. No new UI, generation, physics or networking.

## Full-game direction (HQ comment 7330482043)
Immutable regression 004: actual site artifact 15554383794 / e9991979, all 44 payload hashes;
do not replace or call this a city. New development client is the same gameplay shell with
free location-based exploration: real verified plans and their final parcel lineage,
grounded visits, signed A09 notes in unambiguous canonical rooms, 10m visited atlas.
The curated route remains an acceptance check, not a player obligation.
`node district-exploration-test.mjs VERIFIED_004_SITE` uses real A04/A05 records;
synthetic observations only test validation boundaries. `node district-session-test.mjs`
tests A10 orchestration with protocol doubles, NOT real GPU/physics streaming.
`node stage-development-client.mjs VERIFIED_004_SITE NEW_OUTPUT` stages a development
client without modifying any canonical record, original artifact or WorldId. No new city
geometry yet. The runtime district session consumes A01 verified windows, A02 actual GPU
audit and A07 proposed loadDistrict/replaceDistrict; no activation until reviewed API and
real city outputs. A09 still exact accepted WASM, replicated=0. E1 disabled.
Known 004 failures: strict frozen A04 fmt, A06 neutral color threshold, complete route
acceptance pending. Firefox software WebGL2 requires headed Xvfb/Mesa; mouse drag is
separately exercised, no fake relative mouse events. 30-minute P8-12 not complete.
