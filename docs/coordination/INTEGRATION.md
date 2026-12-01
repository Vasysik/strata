> **Iteration 2 update:** [C1.md](C1.md) and [VERTICAL_SLICE.md](VERTICAL_SLICE.md) supersede earlier candidate formats and merge waves. Existing threat ADRs remain applicable pending owner approval.

# A00 — integration and ADR candidates
Status: proposed, P0-12 (#3). Baseline 02e31188172d7fb1af539fd6bc54946d884bf319. Main contained prototype/{index.html,standalone.html,game.js,core/Cargo.toml,core/src/lib.rs}, baseline workflow and tools/check_baseline.py; README calls it experimental. The existing README mentions a differently named standalone file: A11 should verify actual standalone.html. Initial search returned no status checks or PR-triggered workflow runs; that API does not cover all push runs. No green CI inferred. Current A00 environment lacks cargo/rustc and direct github.com DNS; GitHub connector can write. No browser/GPU or real network tests performed here.

## P0 gates and dependency matrix
| Gate | Upstream | Owner/evidence | Blocks |
|---|---|---|---|
| P0-01 | baseline | A11 + A00; real browser source + standalone, limitations | replacements |
| P0-02 | baseline | A01; pinned workspace, lock, native/WASM root build | production crates |
| P0-03 | 01,02 | A11; fmt/clippy/tests/artifacts and failing negative fixture | merge gates |
| P0-04 | 01,03 | A11; Chromium/Firefox input/chunks, actual renderer tier | browser replacement |
| P0-05 | 02,12 | A01 + A00; canonical genesis vectors/validation | world identity |
| P0-06 | 02,12 | A01; fixed point, negative/overflow/rounding properties | terrain, physics |
| P0-07 | 05,06 | A01; stage isolation, stable IDs/permutation | all generation |
| P0-08 | 03,05..07 | A01+A11; native x86_64/ARM64 and actual WASM bytes | canonical production |
| P0-09 | 01,03 | A11+component owners; seed/route/hardware/latency/memory/time | perf claims |
| P0-10 | 05,09 | A11+component owners; renderer/version/chunks/network status, secret-free logs | diagnosis |
| P0-11 | 05,12 (experimental before) | A08+A11; three browsers, two independent relay endpoints, loss, TURN-only | network architecture |
| P0-12 | baseline, parallel feedback | A00; ADRs, threat model, browser tiers, relay budget, owner review | stabilization |

Suggested merge waves, not authorization: (1) A00 docs and agreed A01 contract/workspace; A11 baseline CI can run in parallel, root-workspace CI follows A01. (2) deterministic vector implementations and verified matrix; (3) A02/A03/A07 semantic fixtures, A04 history, A05 architecture then A06 decay; (4) A08/A09 network/persistence spikes in parallel with terrain, production gated on contracts and real-network evidence; (5) A10 vertical integration. Experimental PRs may be reviewed earlier if isolated, without claiming production tasks complete. All branches must be retested against integrated main before owner-authorized merge; no draft/failed/unresolved dependency is merge-ready. Do not wait for unrelated art to run network feasibility.

## ADR-01 — world identity and migration (proposed)
One owner-approved genesis, immutable generator digest and semantic version; same seed is insufficient. Nodes reject incompatible world IDs and protocols before accepting data. Render-only improvements preserve canonical identity, caches keyed by world/generator + semantic/mesh version. Semantic generation change needs explicit compatible migration proof or opt-in new genesis; never silently regenerate. Migration proposal lists old/new manifest, mapping of IDs, supported events, snapshot export/hash, dry-run, rollback and old-client behavior; keep old read-only view/backup until approved. Dev/test genesis never claims to be production.

## ADR-02 — bounded federation (proposed)
Native independently operated nodes supply discovery/signaling/relay/storage; browser peers are not durable servers. Multiple bootstrap choices, bounded AOI and neighbor handover, expiring leases. WebRTC unreliable pose vs reliable control, HTTPS/WSS relay fallback and self-hosted TURN. No mandatory account, hostname, Google STUN or global all-to-all mesh. Configured independent operator trust for initial replicas; no claim of permissionless consensus or anti-cheat. No scarce economy/arbitrary demolition in 1.0; only convergent authorized traces. Owner must approve trust policy and deployment.

## ADR-03 — browser/render compatibility (proposed)
WebGPU feature detection + adapter/device creation, not user-agent guess. Device lost -> bounded rebuild or documented WebGL2/CPU compatibility tier; clear unsupported state if neither works. Native/WASM semantic bytes must match; GPU floats, interpolation, lighting and LOD are visual only. Web workers with bounded queues and cancellation; no mandatory shared memory (cross-origin isolation required for that optional tier). HTTPS for secure-context features, local testing on localhost; offline standalone explicitly solo. Test Chromium/Firefox desktop, mobile matrix, actual backend and capture route, input focus/pointer lock, resize, context/device loss; no fake screenshots or FPS. Preserve baseline until replacement passes.

## Threat register and acceptance
| Threat / trust boundary | Mitigation | Required adversarial evidence / residual risk |
|---|---|---|
| Sybil and resource abuse | per-session/key/IP/operator quotas, bounded peer lists, rate/size budgets, local mute, optional beta admission | floods and churn; keys do not prove unique people, IP quotas affect NAT users |
| Replay/forged durable events | domain-separated signatures, world/author binding, event hash dedup, per-author counter and dependency validation | duplicated/reordered/forged/cross-world events rejected or idempotent; signatures alone do not ensure authorization |
| Equivocation | quarantine conflicting same-author counter branches, deterministic conflict record, explicit recovery policy | opposite arrival order gives equal visible state; do not silently select first arrival |
| Partition | separate presence; local outbox and bounded anti-entropy for allowed edits, deterministic merges | two partitions reconnect in different orders, equal snapshot hashes; no global realtime guarantee |
| Replica loss | target three independent operators, durable ACK after transactional write, export/restore, degraded/pending UI | kill nodes and restore from backup; zero surviving copies can lose data |
| Generator/schema mismatch | handshake compares world ID, protocol and generator; strict decode; cache segregation | mismatched client fails explicitly, rollback tested |
| Malicious discovery/relay | user-controlled bootstrap list, lease expiry, encrypted transport, auth challenges, bounded reconnect | one node unavailable, alternate path, no silent dependence; operators can censor or observe metadata |
| Browser input/parser/XSS | length before allocation, typed limits, sanitize note UI, fuzz, no remote script execution | malformed/truncated/oversize and script-like text tests |
| Privacy/key theft | local key export with user control, revocation design, no default telemetry, relay-only option | no keys in logs; relay operators still see metadata and direct P2P exposes addresses |

### Relay capacity decision
For N relayed active clients, pose frequency f Hz, measured full frame S bytes and mean AOI recipients k, approximate relay ingress N*f*S and egress N*f*S*k bytes/s (excludes control, retransmissions, TLS/UDP overhead, TURN allocation and media). Example planning assumption only: N=100, f=10, S=128, k=8 -> 128000 B/s ingress, 1024000 B/s egress (~8.19 Mbit/s); continuous egress ~2.65 TB/30 days decimal. Price = measured billable GB × operator tariff + compute/storage; no current vendor quote. Measure actual wire traffic and hotspot scaling, reject unbounded fanout, apply backpressure and per-node budget. TURN-only raises cost; offer explicit relay privacy vs bandwidth trade-off. No live service or external relay created by A00.

## Review and rollback
A01/A08/A09 must review C0 before adoption. A03/A04/A05/A07 verify units, clipping and semantic lineage; A02/A10 check WASM buffer ownership/copy bounds. A11 should run the standalone conformance oracle, then compare native+WASM vectors from A01, not substitute Python for Rust. Revert this docs-only + experimental PR if incompatible; no main/prototype migration. Next: reconcile actual agent reservations, compare A01 encoding, agree one versioned schema and record review evidence.
