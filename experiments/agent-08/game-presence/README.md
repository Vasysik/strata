# A08 game-presence handoff (local integration, not another world viewer)

P6-04 / P6-08 / P6-10 / P6-12 / P8-07. The owner-accepted #23 remains at 66583d02fd20e788269aaecfe2d69c1dd5503372. No change to frozen 004 or accepted A09, no semantic generator work. The product consumes actual A10 game physics/render/storage, not a second game. This PR changes only A08-owned code and a test-only stage adapter, never A10's branch.

## A10 integration contract

Use its existing verified manifest and the actual A07 scene snapshot's `pose` (tick u64, global feet i64 cm, yaw/pitch signed centidegrees, velocity cm/s, stance). `runtime.networkManifest()` returns a copy of the exact 160 bytes already verified by runtime; `runtime.networkPose()` returns a copy of the actual controller pose, or null until available. No writes or derivation from visual camera/terrain. A10 invokes `presence.observe()` after successful physics advance/observation/render; C1 sends at existing bounded cadence. Install `installPresence(runtime,bound.world)` only for an explicitly authorized local connected build; standard offline package must not include/enable this module. User clicks connect; wait for first real sample before lease; disconnect leaves gameplay and notebook intact. A08 display uses authenticated nearby peers, distance and current atlas cells; no new renderer, no avatar geometry until A02/A10 agree real render instances. Do not treat auth as physical collision authority.

C1 still uses two configured local node endpoints. E1 and kind5 event sending are not exposed by the UI. No automatic external endpoint, no public network, no operator/replication claim. The actual S1 notebook stays signed local replicated=0.

## Reproduction / evidence

The scoped CI fetches A10 original artifact 15554383794 (run 46775751596, e999197905f8b03193042ae8600257567bc104c4) by immutable ID and verifies original ZIP digest cc0f7f91b69677a2ecb9300a12b17f18916b4333ce550b4793c49c282dc97dd7. A08 stage verifies all 36 build and 8 legacy asset hashes. Only a separate local copy has three explicit presentation/runtime-seam edits, four A08 files added and a receipt of all original/overlay hashes. Original build.json is historical input receipt, not a release claim. No regeneration. Exact original 004 WorldId 347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b.

```sh
cargo +1.85.1 build --locked
python integration/stage.py --a01 /path/a01 --a07 /path/a07 --a09 /path/a09 --out /tmp/bridge
python game-presence/stage.py /path/actual-a10.zip /tmp/bridge/target/wasm32-unknown-unknown/release/strata_a08_canonical_bridge.wasm /tmp/connected
node game-presence/pose-check.mjs /tmp/connected
python game-presence/browser.py /tmp/connected /tmp/evidence --browser chromium
python game-presence/browser.py /tmp/connected /tmp/evidence-firefox --browser firefox
```

Local actual A07 WASM observation on original A10 artifact: 60 fixed ticks, start global feet [25000,24541,175000], end [25350,24538,175000], zero recoveries/drop. This is native Node execution of real packaged WASM, not browser/RTC acceptance. CI requires real keyboard movement, peer pose trace exact parity, two authentic clients, positive selected-pair traffic, no traffic before opt-in/first pose, bootstrap loss and continued offline play. Capture screenshots and actual logs; preserve old lab tests. If the artifact expires, stop rather than generate substitute data; agree next actual A10 city package.

## Limits and next step

004 is immutable regression input, not a complete city or accepted S1 route. A10 full route and A04/A06 strict gates are still open. No completed 30-minute play, 3D remote avatar, independent operators or public E1. No test site is published; deployment and connected public mode require separate approval. Rollback: omit A08 overlay/module; original offline package unchanged. After actual review, A10 adopts the read-only seam on the real grown-city runtime and packages the same adapter; A08 tests that actual game package. Do not replace root or merge without owner.
