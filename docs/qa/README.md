# A11 prototype QA (issue #12)
Base: 02e31188172d7fb1af539fd6bc54946d884bf319. P0-01/03/04/09 partial, P0-10 existing HUD only. No backlog closure.

From repository root:
```sh
node --check prototype/game.js
python3 tools/check_baseline.py
(cd prototype/core && cargo test && cargo build)
sh prototype/build-wasm.sh
node tests/qa/prototype-golden.mjs
python3 -m pip install playwright==1.51.0
python3 -m playwright install --with-deps chromium firefox webkit
python3 tests/qa/browser_smoke.py --browser chromium --mode auto --out qa-results/chromium
python3 tests/qa/browser_smoke.py --browser firefox --mode auto --out qa-results/firefox
python3 tests/qa/browser_smoke.py --browser webkit --mode auto --out qa-results/webkit
python3 tests/qa/browser_smoke.py --browser chromium --mode cpu --out qa-results/cpu
python3 tests/qa/browser_smoke.py --browser chromium --mode offline --out qa-results/offline
```
Auto modes require the game's HUD to report Rust/WASM; a compiled but unused module fails. CPU mode intentionally denies WebGL2 and still requires WASM. Offline uses actual file URL and JS fallback; no external connections. Real screenshots, Playwright traces, console/request failures, frame samples summarized in metrics JSON. Auto may use CPU if WebGL2 unavailable; GPU hardware run remains required for GPU acceptance. No WebGPU in baseline. A failed launch cannot provide a screenshot; Actions logs remain evidence. No synthetic FPS or external federation claims.
The six exact hash fixtures and five tolerant float terrain fixtures are independently calculated from v1 equations; they do not prove canonical cross-platform deterministic fixed-point generation. Negative controls mutate source/exports; 441 samples check finite values and repeatability.
A01 owns pinned toolchain, lockfile, workspace and canonical golden vectors; baseline jobs use runner Rust and record versions. Existing Rust source is visibly not rustfmt-formatted; fmt/clippy remain strict checks, not disabled. Ask A01 to coordinate formatting rather than editing its files here. A02/A08 must provide accepted renderer/generation/network metrics. Experiment harness contract proposal: standalone Cargo.toml with [workspace], no secrets, run cargo test --manifest-path <approved path>/Cargo.toml; A00/A01 approve explicit manifest list before wiring into CI. Do not execute arbitrary discovered scripts.
Benchmark schema: benchmarks/a11-reference.json. Short smoke route at 640x360 measures browser rAF intervals, not five-minute performance gate. Full 1280x720 five-minute route, RSS, heap, cold network throttling, generation time and relay bandwidth/latency remain open. No target is reported as measured. No production deployment. Rollback: revert A11 additions, existing baseline unchanged.
Local environment lacked Rust and DNS to GitHub; independent numerical fixtures calculated using Python, actual repository/browser/WASM execution pending Actions. No CI success claimed before run.

## Isolated experiments (iteration 2)
Workflow `a11-experiments.yml` runs each explicitly allowlisted A00–A10 snapshot in a separate Ubuntu 24.04 hosted job. Matrix SHA is immutable; refresh entries after inspecting the corresponding PR HEAD, never silently substitute a moving branch. Checkout of QA and subject are separate; no secrets, write token, self-hosted runner, deploy, cache or pull_request_target. Checkout credentials are not persisted. Workflow definitions on unreviewed same-repository branches are not themselves a security boundary: do not grant repository secrets to experimental jobs. Run `bash tools/qa/run-experiment.sh 03 /path/to/subject /path/to/evidence` from QA checkout after installing Node 22, Python 3.12, Rust and applicable browser dependencies. Use fresh output directory and set RUNNER_TEMP for repeat fixtures. Missing committed Cargo.lock is an explicit failure; generate a diagnostic lockfile and upload it for owner review without pushing to subject. Every command has its own exit code and log; fmt failure does not suppress later tests. Artifacts include source SHA and status.tsv, actual exports and screenshots/traces where supported; no generated output is assumed to exist. Native/WASM compilation is not parity except A01's executable parity. A08 loopback is not external network federation. A10 browser coverage is partial, not full accessibility/audio certification. For agent branches before integration, A11 refreshes pinned SHA in its own branch and runs the matrix; after approval, add a PR-head-specific reusable entrypoint through A00, without requiring each agent to modify shared workflow files. Baseline uses Ubuntu 24.04 and Python 3.12 with Playwright 1.51.0. No production acceptance gates closed.
