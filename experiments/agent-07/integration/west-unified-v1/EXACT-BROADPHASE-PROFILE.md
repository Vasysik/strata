# Exact broadphase prototype; local A07 sync benchmark

This is a prototype on a separate branch, not a selected browser or public build. Compiled change `6958401469e8297e7b0e0324f9e3c1e45e0e3237`; profile harness `715e407b4890331362ccedcffa88df1486bd9976`. Original pinned AGW1 `17848d0f`, renderer, source stages and proven door/terrain interfaces are untouched.

## Why no admission weakening

Strict positive volume intersection requires strict overlap of coordinate projections in X, Y and Z. Precompute exact source integer axis intervals, sort by minimum X, break at the first later minimum X not below current maximum X, check remaining Y/Z intervals and call the same existing i128 signed narrowphase SAT. Strict touching still passes; any actual volume still reaches unchanged exact checking. Includes all source pairs, not a floating point classifier or dropped props. No altered parcel budgets, source closure, body support, actuator safety, terrain cut, API or transaction. Actor validation and guard sweep code not pruned.

Exact actual open-state western/middle/eastern geometry gave 55,416 / 71,787 / 11,551 original potential SAT calls after the old Y gate versus 1,040 / 26 / 861 after exact new X/Z/Y necessary filtering. That is a reduction in directly auditable candidate count, not a prediction of proportional wall time. Native tests pass on exact contact at all 3 axes, mixed broadphase and 8,000 deterministic rotated/negative/positive pairs both input orderings against the original narrowphase.

## Direct replay and latency

Baseline actual staged `03484eb3753953874fd9d1c367fa80134d85d359f6d7a7974f39126834705fc0`; candidate canonically remapped SHA-256 `52209fc48d5f73bb251eb8a881f369f8bb692245067e3f4c2b684308a52f0b91`. Rust 1.85.1, Node 24.22.3, Xeon Platinum 8573C, five fresh processes per build with alternating order. App source files were copied read-only; no network or renderer calls in the measured replay. All 10 actual receipts PASS and compare **byte-identically** after removing only timing/build/scope fields. Includes exact original route, cellar and both returns, actual historic door persistence and contact, stale and tampered inputs, previous sealed pose and rollback.

Milliseconds first accepted A07 `prepare`, median / p95 (nearest rank; n=5 per direction, so p95 is that direction's max). Source bytes resident. Invalid UI-equivalent/rollback checks are replayed in identical order with each build, but omitted from timings shown. This is controlled relative evidence, not a clean cold browser E2E sample.

| Transfer | Pinned baseline | Prototype |
|---|---:|---:|
| W→M | 106.28 / 108.33 | 98.63 / 99.72 |
| M→E | 66.94 / 93.58 | 63.43 / 64.19 |
| E→M | 104.16 / 109.00 | 97.42 / 100.63 |
| M→W | 108.35 / 110.47 | 100.58 / 103.60 |
| Pooled (n=20 each) | 105.34 / 109.37 | 98.02 / 102.89 |

Pooled direct reserve + byte copy median/p95 0.43/0.62 to 0.41/0.56 ms. Final direct validate + commit + seal 5.71/8.67 to 5.95/7.00 ms. These are separate actual synchronous native operations in the same authored route, not predicted from rAF.

Run base and prototype with the original route, exact C1, same 37 original parcel files and overlays:
```sh
P=experiments/agent-07/integration/west-unified-v1
cargo +1.85.1 test --locked --release --manifest-path "$P/Cargo.toml"
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/profile-unified.mjs" "$P/test-unified.mjs" WASM CARRIER INDEX PARCELS HEAVY HEN CUT LOWER UPPER ROUTE
```

## Browser separation and next decision

Pinned real Firefox hosted route [46987511354](https://github.com/Vasysik/strata/actions/runs/46987511354), forward source/project wall 804/693 ms, GPU staging 194/75 ms, actual synchronous publication span 540/281 ms. The last spans include reservation/copy, A07 prepare/validate/commit/seal, A02 retention and app checks; **not source I/O**. Dry witness reached actual cellar and returned above ground before a later route drift. This browser witness does not run the prototype. It would be wrong to subtract the Node difference from those browser times or claim a fixed hitch. The moderate ~7% platform-local pooled p50 improvement does not justify changing the current playable pin. Measure direct phase markers in both actual browsers on the latest paved route first; if synchronous prepare still dominates, profile exact decode/canonical re-hash/projection/World construction rather than assume remaining cost is SAT. Do not promise worker handoff of WASM heap/controller state; none is implemented here.
