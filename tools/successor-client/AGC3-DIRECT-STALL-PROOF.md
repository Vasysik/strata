# AGC3 direct stall attribution experiment

[Exact browser rerun](https://github.com/Vasysik/strata/actions/runs/46971933101) retains the original pinned street runtime, producer, C1 terrain and A07/renderer WASM on disk. The experiment is independent and has no release/deploy path.

Playwright intercepts only its own served `successor-agc2-runtime.mjs` resource. It first validates original SHA-256 `b1a6ac7eb2a33546d10671445cea2025215ef790a86af25338fc4427b95ed839` and requires each literal instrumentation insertion exactly once. The diagnostic response is different bytes because of duration observers, not altered renderer or physics algorithms. Both response hashes are in receipts. No production module or assets otherwise change. Timers preserve original key and mouse I/O, call order, values, exception flow, exact geometry, validity and rollback checks. A nonmatching source fails closed.

The same real keyboard out-and-return produces all four transitions. The browser probe now times these actual operations, not inferred solely from animation scheduling:

- Exact source cache/fetch wall; JS decode, digest, projection/catalog and A02 WASM projection; expected and measured GPU catalog checks.
- Renderer staging wall and measured synchronous WebGL transfer/readback methods, preserving per-call intervals and separating buffer upload from CPU readback.
- Packet serialization, WASM reservation, byte copy, actual A07 prepare export, A07 revalidation/commit/seal individually; entire atomic publication span with original GPU retention, retirement and pause/resume.
- Same once-spawned forward/back route, RAF and motion-timing controls as prior study; exactly five A07 prepares (one cold and four swaps) and exactly four paired publication spans required.

Async wall spans include scheduling and must not be added to nested direct CPU durations. WebGL synchronous timings may include waiting for previously submitted GPU/software work, not GPU hardware execution. Direct WASM prepare measures synchronous elapsed caller time, including actual source revalidation/geometry construction but excluding source network and later explicit validate/commit/seal calls. Use `summary.json` and `probe.json` together for independent attribution to exact phases. No hitches claim generalized across devices or 30-minute soak.

## Exact result, both browser routes PASS; performance does not pass a no-hitch expectation

| Measured | Chromium 140 (AMD EPYC 9V45) | Firefox 141 (Intel Xeon 6975P-C) |
|---|---:|---:|
| Visible rAF samples; p95 / p99 / max (ms) | 4,761; 16.8 / 33.4 / 516.6 | 4,876; 17.16 / 17.22 / 407 |
| Gaps >100 ms / >250 ms / >1000 ms | 3 / 1 / 0 | 5 / 3 / 0 |
| Input-to-first-motion, n=6, median / worst (ms) | 24.7 / 29.4 | 18 / 29 |
| Live native A07 prepare, four swaps (ms) | 80.3 / 39.2 / 59.7 / 49 | 405 / 188 / 401 / 376 |
| Atomic publication, those swaps (ms) | 84.6 / 41.7 / 63.3 / 53.5 | 413 / 195 / 410 / 384 |
| Worst renderer stage wall / readback CPU sum / worst one synchronous readback (ms) | 762.7 / 379 / 357.1 | 207 / 27 / 6 |

The three largest Chromium gaps (516.6, 250, 166.6 ms) overlap renderer staging. The decisive cold transition records a 357.1 ms synchronous readback. Readback by itself does not account for all renderer staging time. Firefox's three largest gaps (407, 406.82, 373.08 ms) overlap actual blocking A07 prepares (401, 405, 376 ms); stock explicit validate and commit at timer floor, final seal ≤6 ms, packet encoding ≤2 ms, copy and reservation each ≤1 ms. These worst gaps had no fetch or producer in flight. Neither result infers dedicated GPU execution time, and different software-WebGL runners/hosts rule out a controlled browser speed comparison.

Chromium archive 15656405317 SHA-256 `6dc40e6ba94812d15cd62862c731e6c1f37d28a5ad4124f130f0326d80266308`. Firefox archive 15656365402 SHA-256 `d0d529c4521e7a53d20d4f1c21016a0dba4dd3255140fc02bbb1516ec3ae60e0`. Workflow head `7709b8e6b8593c89764a1b191894a59ded6a154c`, instrumented response SHA-256 `31afc225344fd9064ee21117ec06b38533c427376ca938199745b32cd8cf3731`.

An optimization should rerun the same exact change on both engines and preserve old evidence, exact packet binding and fail-closed conditions, dual publication rollback, and all collision limits. Do not remove GPU validation or skip state-dependent physics validation solely to improve this metric. No 30-minute soak.
