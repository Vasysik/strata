# STRATA 1.0 — roadmap

## Product scope
One logical world with one genesis manifest; no server selection as world selection. First-person exploration; custom pixelated 3D; gray abandoned modernism, panel housing and retrofuturism. Generate nature, then settlements, industry, transport, construction, renovation, decline and abandonment. Multiplayer presence, discovery, communication and persistent player traces across independent operators. Finished exploration game, not a promise to simulate every individual human. Combat, economy, NPC society after collapse, competitive ranking, voice chat and arbitrary land ownership are optional post-1.0 ideas. The scope is a proposed baseline for owner review.

## Prototype audit
JS renderer (WebGL2 and CPU rasterizer), basic per-lot boxes, value noise, urban density, local streaming, first-person movement and direct pose messages. Rust core implements noise, hash, urban density and ground height using f64 and i32 hash coordinates; two unit tests check simple properties, not cross-platform golden vectors. Manual WebRTC exchange and local BroadcastChannel are not federation. No durable world changes, actual historical simulation, interiors, hydrography or security layer. Rust, GPU and external P2P not yet verified.

## Phases
| Release | Phase | Scope weight | Exit gate |
|---|---|---:|---|
| v0.1.1 | P0 Foundation | 4% | Native/WASM CI, browser smoke, versioned genesis, golden vectors |
| v0.2 | P1 Engine/player | 12% | Rust renderer, physics, streaming, browser performance |
| v0.3 | P2 Nature | 10% | Region hydrology, erosion, biomes, order independence |
| v0.4 | P3 History | 13% | Multi-era settlements, growth and causal event logs |
| v0.5 | P4 Architecture | 15% | Traversable buildings, floors, stairs, transport, graph validation |
| v0.6 | P5 Decay/art | 10% | Weather, materials, vegetation, acoustics, ruins |
| v0.7 | P6 Connected world | 12% | Discovery, P2P/relay, AOI, failover on independent hosts |
| v0.8 | P7 Persistence | 11% | Signed events, replicas, offline convergence, adversarial tests |
| v0.9 | P8 Game | 7% | Exploration loop, history, maps, co-op, accessibility |
| v1.0 | P9 Release | 6% | Load, security, reproducibility, independent-node install, recovery |

Weights are proposed scope accounting, not engineering hours or current progress. Progress = accepted task weight within each phase; untested code is not completion. Tasks in docs/BACKLOG.md. Network/persistence risk spikes start in P0/P1 while terrain/art proceed independently.

## First four PRs
1. P0-01..04: baseline, Cargo workspace, fmt/lint/test, native/WASM build, browser smoke.
2. P0-05..08: genesis encoding, deterministic math, PRNG, IDs and golden vectors.
3. P0-09..12: performance fixtures, diagnostics, 3-client/2-relay networking spike, threat model.
4. P1-01..04: replace height/mesh data path with Rust API, wgpu WebGPU renderer or measured WebGL2 bridge; semantic native/browser equivalence.

## Proposed acceptance targets
- Desktop median 60 FPS and p95 frame time <=33 ms on published reference route at 1280x720 window/640x360 internal; midrange mobile median 30 FPS lower quality. Reference device, GPU, browser, memory, capture and five-minute route recorded. No guaranteed hardware performance before tests.
- Cold load <=10 s at 20 Mbps simulated network and <=25 MB compressed initial transfer; desktop typical memory <=512 MB, mobile <=256 MB target. No world-size-dependent download.
- Canonical bytes and hash equal across native x86_64, ARM64 and WASM for golden regions, negative coordinates, border cases and randomized exploration order. Render floats are not canonical.
- Three independent operators, two bootstrap choices, TURN-only test; lose one bootstrap/node and continue without world reset. Real browsers on different networks.
- Load test 1000 simulated concurrent users across regions, 50 in one hotspot; publish bandwidth, latency, CPU, peak memory, topology. Ten real browser users before public beta. Target p95 remote movement presentation <=250 ms at documented 50 ms RTT/1% loss.
- Partition/reconnect, duplicates, reordered/fuzzed events, independent replica convergence for allowed edits, snapshot restore. Three independent replicas durability target; zero replicas means no durability guarantee.
- Fixed-seed art review, 30-minute first-person route, no debug console required, navigable critical paths and meaningful place history.

## Release operations
Immutable generator manifests and versioned protocol. Client and nodes released separately. CI builds web and Linux amd64/arm64; Docker Compose, configurable bootstrap, storage limits and TLS behind reverse proxy. Publish upgrade, rollback and old-world compatibility. No silent regeneration of released canonical world. No production deployment until owner confirms domain and operator settings.
