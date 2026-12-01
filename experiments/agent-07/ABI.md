# A07 browser physics handoff v1 (experiment)

A02/A10 import `createScenePhysics` from `web/scene.mjs`. Build the existing Rust cdylib; instantiate one instance per local player. No competing renderer and no independent canonical record codec. `AS07` is an internal, bounded typed JS-to-WASM transfer envelope only, never persisted or sent over the network. A01 verifies canonical records, manifest, WorldId, type hashes and digests before this adapter. A07 checks equality and structural correspondence; it cannot establish cryptographic authenticity from asserted hashes alone. A02 reports hashes of batches it actually uploaded, not hashes copied blindly from physics. Do not mix worlds or claim acceptance before real same-source integration.

## Typed scene object
All IDs are exact lowercase 64 hex; cm values are safe integers, decimal strings, or BigInt. Arrays are X east, Y up, Z south. JSON file uses decimal strings for large integers. Sort components, colliders and portals by canonical ID, do not synthesize missing data.

- scene: worldId, origin (local frame global cm triple), horizontalLimit, verticalLimit, finalEpoch, spawn (global road feet cm triple), plan, colliders, tiles.
- plan: worldId, sourceHash (C1 type4), origin (global cm), components [{id,material,min,max}], portals [{id,from,to,min,max,kind,blocked,waypoints}]. All bounds/waypoints local cm relative to plan origin.
- colliders: [{id,component,sourceHash,origin,shape:0,min,max,vertices:[]}], exactly one matching AABB per plan component, matching bounds and hash.
- tiles: [{worldId,sourceHash (C1 type10),chunk:[cx,cz],origin,epoch,layer:1,stepCm:1000,material:1 or 3,heights:[121 signed cm values]}]. 1..64 tiles, all finalEpoch, 11x11 z-major, same seam heights. No missing engineering fallback. One building plan per S1 scene. Terrain prisms are conservative near edges; exact top triangles shared with A02, no separate height generator.
- renderer source catalog: {worldId,planHash,tileHashes:{"cx,cz":"64 hex"}} from actual verified GPU batch sources.

```js
import {createScenePhysics} from "./scene.mjs";
const sim = await createScenePhysics();
sim.load(scene, rendererSources);
const snapshot = sim.advance(elapsedNs, {
  focused: true, x: worldX, z: worldZ, climb: 0,
  sprint: false, crouch: false, jump: false, interact: false,
  yaw: 0, pitch: 0
});
renderer.setCamera(snapshot.eye, snapshot.pose?.yaw, snapshot.pose?.pitch);
const events = sim.events();
```
The renderer method shown is conceptual; A02 implements its real camera API. `x,z` are normalized world direction, not local WASD. Angles centidegrees yaw [-18000,18000), pitch [-9000,9000]; yaw 0 = -Z, positive toward +X; positive pitch looks up (A02/A08 confirmed). Eye always derived from same controller snapshot: X/Z equal feet, Y +1.63m standing or +0.98m crouched. No camera movement independent of collision. Render interpolation only between valid snapshots, never authoritative.

Fixed 60Hz accumulator, elapsed ns clamped 250ms. Focus required explicitly; clear held input on blur, hidden, pointer lock loss. Jump and interact rising edge. Scene load is explicit reset/spawn (reject relocation >0.5m); failed load leaves old scene untouched. `recover()` explicit, increments count; automatic recovery counted too. Route fails on any recovery or >0.55m displacement per tick. No teleports between checkpoints.

Snapshot: feet/eye local meters, grounded, material (supporting MaterialId, 0 none/unknown), tick/recoveries/droppedEvents BigInt. pose = null when invalid/recovery discontinuity, otherwise {tick:BigInt,feet:[BigInt;3] global cm,yaw,pitch,velocity:[i32;3] cm/s,stance:0/1/2,flags:0}. Velocity measured at last completed tick; A08 samples <=20Hz and supplies author/session/seq, A01 encodes 141-byte PlayerPose. Reset/recovery must be treated as discontinuity by caller (observe counter/event), not ordinary motion. No anti-cheat.

Events drain bounded FIFO (512): kind 1/2 proximity enter/exit of unblocked portal volume (not proof of crossing a room), 3 interaction request for nearby portal (including blocked, no door mutation), 4 recovery (zero ID). Each carries portal ID and tick. Overflow visible in droppedEvents; do not treat as durable history. A10 controls interaction affordance and state; blocked door solids must already be in producer geometry. No network/durable event emitted by A07.

## Reproduce with real producer exports
`node web/s1-route.mjs WASM scene.json renderer-sources.json route.json output-dir`; checkpoints array {phase,feet:[global cm],strict:boolean} from A05 actual portal graph plus road/entry from A04, ordered street -> entry -> stairs -> apartment -> return. Return final strict; no world regeneration or position writes. Failed waypoint persists CSV, summary and error. Requires A03 engineered type10 exports and A05 typed export (requested in PRs); do not populate with invented data or label synthetic ABI test S1.

Low-level WASM exports `a07_scene_buffer(len)` (Rust-owned zeroed staging allocation <=32MiB), `a07_scene_commit()` (consumes bytes, transactional), `a07_scene_advance`, `a07_scene_read`, `a07_scene_i64`, `a07_scene_event_next/tick/id_word`, `a07_scene_recover`. Only JS wrapper is public candidate API. Status 0 success, 1 not loaded, 2 bounds/invalid input, 3 source mismatch, 4 unsupported shape, 5 unknown kind/version, 6 resource limit, 7 invalid ID. No raw pointer dereference in Rust; JS re-acquires memory after allocation, no retained views. Single-threaded; no stale input between loads. No release commitment before A00/A01/A02/A10 review.

## Iteration 4 freeze and route evidence

The createScenePhysics interface and AS07 v1 byte layout are unchanged from 92ffee4. A02 camera handoff (8362157), A05 typed export (f5804eb), A10 runtime consumer (a93463f), and A08 pose mapping (cf5c0aa) use this interface. Freeze the integration contract, not production acceptance. Rustfmt only in scene.rs; no new physics mechanics. Browser smoke now executes the existing synthetic AS07 test in real Chromium as well as the old diagnostic UI.

For actual primary route parity, use the same verified producer package and A02 GPU source catalog:
```sh
python3 web/s1-browser-route.py http://localhost:8080/ physics-scene.json renderer-sources.json route.json browser-route
python3 web/compare-route.py A05_OUTPUT browser-route renderer-sources.json > parity.json
```
The browser route driver uses the native A05 steering, one fixed tick per step, horizontal/vertical displacement limits 0.20/0.40m, strict phase endpoints, exact camera/body check and global pose quantization check. Comparison is by contiguous tick including spawn, tolerates 0.1mm for native CSV rounding, fails different hashes/tick counts or missing primary native PASS. A05 extra roof/basement traces are outside the primary route. The Chromium runner does not render: A10's actual composed gameplay and A02 GPU catalog/screenshots are separate mandatory evidence. Never pass CPU-only renderer-sources-native.json as GPU proof. The result remains blocked until actual producer data exists.
