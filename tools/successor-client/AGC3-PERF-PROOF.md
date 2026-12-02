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
