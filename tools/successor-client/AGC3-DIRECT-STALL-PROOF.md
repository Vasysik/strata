# AGC3 direct stall attribution experiment

[Exact browser rerun](https://github.com/Vasysik/strata/actions/runs/46971933101) retains the original pinned street runtime, producer, C1 terrain and A07/renderer WASM on disk. The experiment is independent and has no release/deploy path.

Playwright intercepts only its own served `successor-agc2-runtime.mjs` resource. It first validates original SHA-256 `b1a6ac7eb2a33546d10671445cea2025215ef790a86af25338fc4427b95ed839` and requires each literal instrumentation insertion exactly once. The diagnostic response is different bytes because of duration observers, not altered renderer or physics algorithms. Both response hashes are in receipts. No production module or assets otherwise change. Timers preserve original key and mouse I/O, call order, values, exception flow, exact geometry, validity and rollback checks. A nonmatching source fails closed.

The same real keyboard out-and-return produces all four transitions. The browser probe now times these actual operations, not inferred solely from animation scheduling:

- Exact source cache/fetch wall; JS decode, digest, projection/catalog and A02 WASM projection; expected and measured GPU catalog checks.
- Renderer staging wall and measured synchronous WebGL transfer/readback methods, preserving per-call intervals and separating buffer upload from CPU readback.
- Packet serialization, WASM reservation, byte copy, actual A07 prepare export, A07 revalidation/commit/seal individually; entire atomic publication span with original GPU retention, retirement and pause/resume.
- Same once-spawned forward/back route, RAF and motion-timing controls as prior study; exactly five A07 prepares (one cold and four swaps) and exactly four paired publication spans required.

Async wall spans include scheduling and must not be added to nested direct CPU durations. WebGL synchronous timings may include waiting for previously submitted GPU/software work, not GPU hardware execution. Direct WASM prepare measures synchronous elapsed caller time, including actual source revalidation/geometry construction but excluding source network and later explicit validate/commit/seal calls. Use `summary.json` and `probe.json` together for independent attribution to exact phases. No hitches claim generalized across devices or 30-minute soak.
