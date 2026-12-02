# Independent AGC3 browser frame-gap and generator profile

This branch adds a QA fixture and no runtime, renderer, physics, source producer or deploy changes. It uses the exact 2905d04 source/assets seen by browser run [46969245766](https://github.com/Vasysik/strata/actions/runs/46969245766). The previous browser run proved one west→middle transfer and two independent short approach scenes; its 24 m core leg, frame counters and request logs cannot establish frame-gap/input/generation latency or middle→east browser continuity. A full route had already been independently verified in physics-only Node/WASM.

The fixture takes original browser keyboard/mouse input along the four City centerline waypoints, outward and back, in one Playwright context and one player instance. It requires exact pose preservation for all four expected seals; the original core path does not include tower/civic or a 30-minute soak. Any incomplete route exports the actually observed prefix and a failure; never label it a full timing acceptance. No renderer audit/stall injection or forced GPU synchronization during measurement. Both engines use the original CI software WebGL, visible Xvfb and 1280×800 viewport; comparison describes those runners rather than everyone's device.

## What the profile measures

- Visible `requestAnimationFrame` scheduling intervals during held W phases, with p50/p95/p99/max and counts over 50/100/250/1,000 ms. Not direct monitor presentation timings. Total route and longest no-pose observations are kept separate.
- Key-handler to first physical displacement of at least 1 cm seen on an observer callback, not OS key-to-photon latency. Censored observations remain explicit. This is a small sample, one trusted non-repeat held-W onset per route leg.
- Browser resource fetch wall/first-byte timing from the real same-origin raw parcel requests. Separately, the exact server wrapper times producer subcall, outer generation+serialize+SHA binding, and the once-computed road getter. HTTP server is sequential, so response wall can include queue and rendering scheduling; durations must not be added as if serial phases end to end.
- WebGL synchronous buffer upload & readback CPU intervals; does not claim GPU execution/queue time. The probe decorates those native prototypes only in the diagnostic browser, records calls >=0.3 ms and never calls a fence. Chromium's supported long-task entries are captured separately; absence of API support is not absence of long tasks.
- Window request/ready/seal observations at approximately 125 ms or slower; precise source request/response timestamps and verified physical transfer receipts are recorded separately.
- Largest RAF gaps list temporal overlap with per-request OS-clock source timing, resource loads, measured WebGL calls and long-task entries. Shared runner processes and scheduler can still correlate these events without any single named cause.

## Run

Use isolated [Actions profile](https://github.com/Vasysik/strata/actions/runs/46970628311); it stages the original exact app without changes. On a locally staged exact source runner, replace only server and test commands:

```sh
python3 serve-agc3-perf.py serve_ensemble.py evidence/generator.jsonl AGC3_PLAYER GEOMETRY EXACT_47_ZIP NATIVE_TSV EXACT_INDEX --street-producer STREET_SOURCE --port 0
xvfb-run -a -s '-screen 0 1600x1000x24' python3 agc3-browser-perf.py LOOPBACK_URL evidence/browser evidence/generator.jsonl --browser chromium
```

Repeat with Firefox. Keep `summary.json`, original `probe.json`, `transfers.json`, generator JSONL, runner/browser version and exact pinned staging build. Any threshold chosen for acceptance requires an explicitly agreed representative device and repeated samples. 

## Measured exact-route results

[Actions 46970628311](https://github.com/Vasysik/strata/actions/runs/46970628311) passed both engines at fixture commit `d0af8c412bebf46190c9abce5f7c6c164b7c1a08`. Independently downloaded, checked and read both verified artifacts: [Chromium](https://github.com/Vasysik/strata/actions/runs/46970628311/artifacts/15653554307), SHA-256 `66f3f389e393c2ab029d0ec9c2b3b4873cd915c6d22c36cbbddca2f152015e59`; [Firefox](https://github.com/Vasysik/strata/actions/runs/46970628311/artifacts/15653679237), SHA-256 `775434e48080ecf4d4deb08ee6819a11a005e702a7b815bce2f9b80424c76e16`. Both completed the six-leg out-and-back with four exact pose-preserving publications and no recoveries; final world ticks 5,164/5,153 and final spawn distance ~0.8 m. Chromium was 140.0.7339.16 on Intel Xeon 6975P-C and Firefox 141.0 on AMD EPYC 7763, both software WebGL. This is one run per engine on different runners, not a controlled browser speed comparison or 30-minute soak.

| Timing during held movement | Chromium | Firefox |
| --- | ---: | ---: |
| Visible rAF interval sample count | 4,182 | 4,847 |
| rAF p95 / p99 | 33.4 / 50.0 ms | 17.10 / 17.12 ms |
| Max visible rAF gap | 533.2 ms | 695.18 ms |
| Gaps >50 / >100 / >250 / >1000 ms | 19 / 5 / 4 / 0 | 11 / 7 / 4 / 0 |
| Key handler→observed motion, median / max (six each, none censored) | 30.3 / 64.8 ms | 26 / 29 ms |
| Parcel HTTP wall p95 / max (51 requests each) | 98 / 617.4 ms | 108 / 801 ms |
| Actual generator p95 / max | 93.90 / 614.40 ms | 102.34 / 797.16 ms |
| Max observed synchronous WebGL call | 437.1 ms | 6 ms |

Cold road-overlay computation took 4.874 s / 7.719 s before movement. The separate parcel callable ran 23 times before movement and 28 while moving in each run. Its walking-phase cumulative generation was 2.162 s / 2.737 s, not UI-thread freeze time. The one ~0.61/0.80 s generation outlier was the civic parcel; it did not coincide with the worst frame gaps. Approximate observed request→renderer-prepared latencies across the four crossings were Chrome 2.50 / .76 / .77 / 1.73 s, Firefox 2.59 / .36 / .49 / 1.53 s; request→seal was about 2.80–3.77 s Chrome and 2.97–4.13 s Firefox, including the deliberate time until the moving player reached valid overlap. Those longer timings are not individual hangs.

The four largest Chrome rAF gaps were 483–533 ms around preparation; each overlapped 281–441 ms of measured synchronous WebGL calls, with no new resource/producer work in that interval. At the actual Chrome seals, smaller ~83–117 ms gaps include observed browser long tasks, without measured WebGL calls in those intervals. Conversely, the four largest Firefox gaps (305–695 ms) fall entirely inside the four measured old→new window observation brackets. They overlap **no** resource, Python source generation or sampled synchronous WebGL call. Firefox did not expose the Long Tasks API here. Medium Firefox 152–169 ms preparation gaps overlap groups of measured buffer/readback calls. Timing therefore distinguishes Chrome graphics readbacks from Firefox publication-related stalls, but does not isolate the Firefox CPU function. The staged client calls the synchronous `preparePhysics(next)` inside `tryTransfer` after independent renderer preparation, so packet encoding/verification or collision rebuild is a strong candidate for finer profiling, not a proven sole cause.

Before larger districts: directly measure packet copy and each A07 prepare/validate/commit call, keep verification/geometry work off the main thread or cooperatively budgeted, and preserve atomic seals. Profile asynchronous WebGL2 audit/readback rather than removing readback/geometry checks. Separately reduce the once-per-server street generation cold cost and expensive serial civic regeneration without conflating those with movement hitches. Retest on a representative real device and a long moving soak.
