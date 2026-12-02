# AGW1 exact one-world coupled west physics

Isolated A07 successor. Compiled source `17848d0fe93c9fe28262af91ce1f1cc2c06ef39a`. Does not edit prior AGC4, AGD5, HEN3, HCL1, WPD1, or canonical 004. Single original controller and world coordinates across exact parcel overlap. No pavilion/scene reset; no fake source terrace, omission to fit cap, paving collision, or automatic browser approval. Pond remains outside this ABI.

## Source-complete bounded near

X/Z m. Every source parcel with inclusive extent intersection is requested, even if a whole raw parcel only partially contributes; then project all effective prisms by the same closed rectangle. Also close over each required original terrain support tile plus every original C1 tile positively intersecting movement rectangle, and all three original neighboring C1s if [-9,5] host is in closure. Original edge equality, support authorization, canonical byte commitments and strict exact positive-volume overlap rules remain enforced.

| Window ID | X (m) | Z (m) | Complete raw parcel count | Original C1 closure | Measured visible effective structure prisms |
|---|---|---|---:|---|---:|
| -11 | [-1100,-970] | [400,600] | 23 | (-11,4/5), (-10,4/5) | 3,258 |
| -10 | [-995,-900] | [400,600] | 19 | (-10,4/5), (-9,4) | 3,500 |
| -9 | [-910,-700] | [400,600] | 6 | (-10,4/5), (-9,4/5), (-8,4/5) | 820 |

Hard physical structure count cap **3,600** unchanged. Dynamic controller's interior overlap after safety margin: W↔M [-994.65,-970.35], M↔E [-909.65,-900.35]. Actual north road motions at z~599 seal around x -990 and -905 (both directions). Off-overlap transition fails closed, no fallback. Bridge UI may prefetch before these thresholds but publish only while actual body belongs to both; never burst stored frame elapsed on thaw. No browser timing measured.

08da: exactly two admitted old interior deck records removed before actual HEN architecture and one authored leaf per door is substituted, preserving actual exterior and piers. HEN physical roster 253 in W/M, zero E. Heavy source overlay projects 48/392/0 and stays independent. Both door states are live player state, not stale input decisions. HCL host [-9,5] is replaced once (only E with current partitions); do not duplicate old target facets. All 94 boundary-filtered true hillside architecture prisms in E; adjacent source remains exact. Terrain guard retains all original unaffected records. No alternate terrain source or bridge mesh.

## Wire and publication

ASCII `AGW1` + 3 existing exact 32-byte IDs (planning context `93a79fb3…`, ensemble `76734aac…`, index `188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3`) + LE `u32 revision, i64 window, u32 entry, u32 heavyVariant, u32 historicVariant`, each variant 1 open or 2 closed. Then LE u32-length-prefixed original manifest; LE u32 terrain count and exact C1 blobs; LE u32 parcel count and actual raw parcel blobs. Finish with ordered heavy overlay iff the tower's source row is present; HEN overlay iff 08da source row is present; then all three cut, lower, upper blobs iff [-9,5] original is part of closure. No blank delimiter for absent sources. 4 MiB bounded buffer, exact indexed originals and hash pins in source. Entrypoint 3 starts historic road, feet (-999.9984,767.93537,512.49)m, facing +X in A10. Other entry IDs follow the original selected street anchors; this route uses 3 once, unchanged across all revisions.

Exports `a07_unified_{reserve,prepare,validate,commit,abort,rollback,seal,advance,read}`. Before seal, only previous sealed state is observable and advance disabled. ABI moves the same actual phase, position, ticks, previous support, and both last-sealed variants/nonce without pose reset. Normal packet cannot alter door mode. If actual current body would lose source contact, leave window overlap or intersect, candidate fails closed. Renderer stages exact same original terrain/selected geometry and retains old data for rollback before a paired seal. No publication if GPU or physics check fails.

`a07_unified_door_prepare(revision,nonce,tag,desired)` allows tag1 original heavy apartment 00A and tag2 original historic HEN, using only source-pinned validated endpoint/continuous guards and existing body. No caller mesh or synthetic pose. Denials 1 absent/busy, 2 outside actual reach/height/ground support, 3 occupied safe sweep/pose, 4 stale, 5 invalid/no-op, 6 historic physical sightline occluded. Ordinary movement is paused from accepted action until abort/rollback/seal. `door_error()` last command return. Revision and accepted global nonce monotonic including discarded actions. No animated interpolation or browser camera claim.

Read 0..11 retain exact AGD/HEN meanings: 0..2 feet XYZ; 3 grounded; 4 revision; 5 ticks; 6 recovery; 7 blocked; 8 active; 9 window ID; 10 effective structural prism count; 11 selected original entry. 12 last heavy state even when detached; 13 heavy overlay count; 14 last historic state even when detached; 15 last sealed door nonce; 16 exact cut mounted; 17 admitted hillside count; 18 admitted historical count; 19 last operated door tag; 20 original tile closure count; 21 real historical eligibility; 22 real heavy eligibility; 23 support material. Eligibility zero while busy. Values in old frame never carry candidate state during provisional.

## Verified actual replay

Rust 1.85.1 native release compile and exact actual complete live Node WASM verification PASS. Local WASM SHA-256 `741c5cdbe38a774c6969d564271bbeb244f02f72f77dff634eb44e6cffaefef4`. Check source `0652fe4308dd007fdb159996c30c9ebb9efa373c` (only test changes), uses authentic City route from `ab6e2a996f03bef01a5bb29dd420785fb6693be3:tools/metro/west-one-world-preflight.json`, exact raw SHA-256 `428702e5ea3bbac251a788a5f518531d17231d06549451cd7f46a5da42ffffdc`. This certifies the existing retained original terrain centers beneath road; **no actual GPU paving data submitted to the controller**.

```sh
P=experiments/agent-07/integration/west-unified-v1
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-unified.mjs" WASM dev-terrain.json "$P/src/ensemble-index.json" PARCELS HEAVY.json HEN.json CUT.json LOWER.json UPPER.json ROAD-ROUTE.json
```

Export 37 exact original parcels + overlays from the independent exact prior stage recipes for AGD5/HEN3/HCL1; no synthetic or test fixtures. Existing authentic street has ~283.36m source chain. Actual motion from historic door after backing to road start, then to hillside street measured 291.9222 m and arrives at tick 8,938. Genuine original street and geometry support, stable W/M/E overlays; after actual same-pose switches at ticks 3,419 and 5,932, same controller descended to cellar Y765.4001 at tick 9,649, rolled back then sealed retry below grade, returned upstairs and out, meets two actual reverse swaps at ticks 13,250 and 15,762, and verifies real historically closed leaf still stops movement at X -990.9485 at tick 18,909. Zero recoveries, full pose and tick equality checked at all transfers, including stale nonces and detached command denial. Heavy selected state survives detach; separate actual dynamic heavy route verified under AGD5, not retested here. Corrupt/missing source, wrong words/start mode, wrong projected destination, permit bypass and stale rollback revision reject. No browser/GPU/performance or new 004 conclusion.
