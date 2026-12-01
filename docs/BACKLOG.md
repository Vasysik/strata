# STRATA — acceptance backlog

All tasks initially open; baseline preservation is not an accepted task until CI and review pass. Each task has a verifiable gate. Within a phase, default equal weight. Dependencies: P0 before production implementation; P1/P2 precede P3 geometry; P3 before P4/P5 historical art; P6 feasibility starts in P0, P7 requires protocol/identity; P8 requires playable engine plus core network/persistence; P9 requires all gates. Parallel work is permitted when interfaces and tests are defined. No task closes solely because code exists.

Evidence for the accepted foundation criteria: [review ledger](qa/foundation-acceptance.md). A checked task is accepted only within its written gate; it does not imply a released S1 world.

## P0 — Foundation

- [x] **P0-01 Preserve v0.1 playable baseline.** Acceptance: source and one-file HTML run; record exact limitations.
- [x] **P0-02 Initialize Cargo workspace and pinned toolchain.** Acceptance: native and wasm build commands work from repository root; lockfile committed.
- [ ] **P0-03 Formatting, clippy, unit and artifact CI.** Acceptance: clean PR runs; intentionally broken fixture fails.
- [x] **P0-04 Browser smoke and screenshots.** Acceptance: Chromium and Firefox launch, input and chunk movement pass; record renderer tier.
- [x] **P0-05 Canonical genesis schema.** Acceptance: encode/decode, version/seed validation and world ID golden fixture.
- [x] **P0-06 Checked fixed-point math and coordinate grid.** Acceptance: negative coordinates, limits, overflow, rounding property tests.
- [x] **P0-07 Stateless stage-keyed PRNG and object IDs.** Acceptance: independent substreams, permutation-invariant golden vectors.
- [x] **P0-08 Cross-platform deterministic harness.** Acceptance: x86_64, ARM64 and actual WASM output identical.
- [ ] **P0-09 Reference seeds/routes/benchmark harness.** Acceptance: publish frame times, memory, region generation time and hardware.
- [ ] **P0-10 Diagnostics and tracing.** Acceptance: in-game renderer/seed/version/chunks/network status; no secret logging.
- [ ] **P0-11 Networking feasibility spike.** Acceptance: three browser clients, two independent relay endpoints, loss and TURN-only test.
- [ ] **P0-12 ADRs and threat model.** Acceptance: world migration, trust boundaries, browser compatibility, abuse and relay cost documented.

## P1 — Engine and player

- [ ] **P1-01 Rust semantic-to-mesh API.** Acceptance: mesh buffers and collision metadata validated from fixture.
- [ ] **P1-02 Rust/WASM boundary.** Acceptance: typed buffers with bounded copies, JS fallback labeled; browser uses Rust path.
- [ ] **P1-03 Custom WebGPU renderer.** Acceptance: depth-tested terrain and buildings rendered by Rust-driven pipeline.
- [ ] **P1-04 Backend capability and fallback.** Acceptance: WebGPU unavailable, device loss, WebGL2/CPU compatibility or explicit unsupported message tested.
- [ ] **P1-05 Camera and coordinate rebasing.** Acceptance: stable near/far geometry and negative large coordinates.
- [ ] **P1-06 Pixel framebuffer and palette.** Acceptance: configurable internal resolution, nearest-neighbor scaling, deterministic visual fixture.
- [ ] **P1-07 Material and lighting pipeline.** Acceptance: shader validation, directional/ambient lighting, tonal gray readability.
- [ ] **P1-08 Fog, sky and depth.** Acceptance: fog correctly hides far terrain, depth ordering across chunks.
- [ ] **P1-09 Chunk lifecycle and workers.** Acceptance: bounded cancellation, cache and prioritized jobs; no stale results.
- [ ] **P1-10 GPU batches and resource lifetime.** Acceptance: instancing, buffer reuse and eviction; five-minute route memory stable.
- [ ] **P1-11 LOD and seams.** Acceptance: adjacent resolutions meet; no cracks or visible jumps on reference route.
- [ ] **P1-12 Visibility culling.** Acceptance: frustum/occlusion measured against uncull baseline; no missing visible structures.
- [ ] **P1-13 Fixed-step physics and controller.** Acceptance: capsule/sweep, gravity, slope, step-up, crouch, stair test.
- [ ] **P1-14 Spawn and recovery.** Acceptance: no inside-wall spawns; deterministic return if stuck.
- [ ] **P1-15 Desktop/touch controls.** Acceptance: input remap, focus loss, pointer lock and mobile touch tested.
- [ ] **P1-16 Engine profiling gate.** Acceptance: reference desktop/mobile performance, cold start and memory reports.

## P2 — Nature

- [ ] **P2-01 Macro terrain field.** Acceptance: connected geographic variation not independent chunk noise.
- [ ] **P2-02 Geology and elevation.** Acceptance: mountains, plains, cliffs and basins vary coherently with seed.
- [ ] **P2-03 Climate and soil fields.** Acceptance: deterministic regional temperature/moisture/soil classes.
- [ ] **P2-04 Hydrology outlet contracts.** Acceptance: neighboring basins agree on border flow.
- [ ] **P2-05 Drainage routing.** Acceptance: downhill flow, depressions and spill paths invariant tests.
- [ ] **P2-06 River/channel and lake generation.** Acceptance: cross-region continuity and stable shoreline.
- [ ] **P2-07 Erosion and deposition.** Acceptance: bounded deterministic changes; no unexplained isolated pits.
- [ ] **P2-08 Coast and floodplain classification.** Acceptance: water/land and risk maps align at borders.
- [ ] **P2-09 Resource and suitability maps.** Acceptance: water, slope, soil, minerals and access explain viable settlement sites.
- [ ] **P2-10 Biome and vegetation fields.** Acceptance: gray-compatible seasonal cover, density derived from environment.
- [ ] **P2-11 Terrain mesh and collision.** Acceptance: shared samples and LOD seam tests.
- [ ] **P2-12 Natural vs engineered height layers.** Acceptance: original terrain remains queryable; no edits leak across versions.
- [ ] **P2-13 Region cache and order independence.** Acceptance: shuffled exploration hashes match, bounded resource use.
- [ ] **P2-14 Nature visualization/debug atlas.** Acceptance: watershed/slope/climate/resource layers and golden region exports.

## P3 — Historical civilization

- [ ] **P3-01 Timeline schema.** Acceptance: seeded epochs, predecessor/successor graph and canonical event encoding.
- [ ] **P3-02 Settlement placement.** Acceptance: water/access/resource/risk criteria; deterministic exclusions.
- [ ] **P3-03 Population/household aggregate.** Acceptance: nonnegative population, housing and migration invariants.
- [ ] **P3-04 Industry and employment model.** Acceptance: factory placement and closure tied to resource/transport demand.
- [ ] **P3-05 Macro trade and migration.** Acceptance: shared edge flows, stable bounded regional exchange.
- [ ] **P3-06 Transport cost surface.** Acceptance: slope, crossings and barriers; deterministic routing tie-breaks.
- [ ] **P3-07 Trunk rail and highways.** Acceptance: connected between settlement nodes, bridges/tunnels flagged.
- [ ] **P3-08 Street network.** Acceptance: arterials before local routes, reachable parcels and loop/dead-end rules.
- [ ] **P3-09 Land parcel and zoning.** Acceptance: no forbidden overlaps, parcel lineage and use category.
- [ ] **P3-10 Cut/fill engineering.** Acceptance: terrain modifications, retaining walls and slope-access constraints.
- [ ] **P3-11 Epoch construction schedule.** Acceptance: housing and jobs demand drives buildings rather than random cubes.
- [ ] **P3-12 Urban density and expansion.** Acceptance: chronological infill/suburbs with coherent growth and land capacity.
- [ ] **P3-13 Utilities and public institutions.** Acceptance: schools, clinics, heating, substations and service accessibility.
- [ ] **P3-14 Industrialization-to-futurism transition.** Acceptance: early fabric persists, later structures replace selected lots.
- [ ] **P3-15 Decline drivers.** Acceptance: deterministic population loss/maintenance collapse/closures reflected in built stock.
- [ ] **P3-16 Historical genealogy and evidence.** Acceptance: each key building/route has era, cause, predecessors.
- [ ] **P3-17 History cross-boundary determinism.** Acceptance: randomized generation sequence gives identical canonical event hashes.
- [ ] **P3-18 Historical atlas and debug replay.** Acceptance: inspect a fixed region in every era and explain three locations from event graph.

## P4 — Architecture and interiors

- [ ] **P4-01 Building grammar and dimensions.** Acceptance: canonical parameters and semantic IDs; no mesh-order dependency.
- [ ] **P4-02 Panel module kit.** Acceptance: repeatable bays, aligned windows, joints and balconies.
- [ ] **P4-03 Low-rise housing typologies.** Acceptance: worker settlement and five-storey layouts from site and era.
- [ ] **P4-04 Mid/high-rise housing.** Acceptance: distinct nine-/sixteen-storey and tower grammars; reasonable footprint/height.
- [ ] **P4-05 Modernist public buildings.** Acceptance: civic hall, school, hospital and retail circulation.
- [ ] **P4-06 Industrial architecture.** Acceptance: factory, warehouse, boiler house, service yards connected to transport.
- [ ] **P4-07 Retrofuturist megastructures.** Acceptance: stepped towers, skywalks, atria, shared circulation; support checks.
- [ ] **P4-08 Terrain-adaptive foundations.** Acceptance: cut/fill, terraces, stilts and multiple ground-level entrances.
- [ ] **P4-09 Floor plans.** Acceptance: room adjacency, area/width, no unintended overlaps.
- [ ] **P4-10 Vertical circulation.** Acceptance: stairs, landings, shafts, floors and intentional barriers validated.
- [ ] **P4-11 Doors/windows/portals.** Acceptance: same openings in façade, interior, collision and visibility.
- [ ] **P4-12 Basements/roofs/service spaces.** Acceptance: accessible where intended, closed areas clearly tagged.
- [ ] **P4-13 Interior furnishing and utilities.** Acceptance: room function and era determine sparse objects and pipes.
- [ ] **P4-14 Road/sidewalk/stair/bridge geometry.** Acceptance: walkable connections across slopes and district boundaries.
- [ ] **P4-15 Rail and station grammar.** Acceptance: platforms, halls, entrances, tracks and disused lines.
- [ ] **P4-16 Underground networks.** Acceptance: metro/service routes and shafts; bounded collision and ventilation proxies.
- [ ] **P4-17 Neighborhood ensemble composition.** Acceptance: courtyards, play areas, garages, squares and empty lots.
- [ ] **P4-18 Lazy interior streaming.** Acceptance: entering building without full-city interior allocation; cache/version tests.
- [ ] **P4-19 Navigation graph verification.** Acceptance: reachability of intended rooms/exits, stair height and door clearance.
- [ ] **P4-20 Architecture art fixture.** Acceptance: diverse ten-site route, readable silhouettes and plausible scale.

## P5 — Decay and art

- [ ] **P5-01 Material taxonomy.** Acceptance: concrete, panel joints, metal, glass, asphalt and exposed surfaces.
- [ ] **P5-02 Weathering model.** Acceptance: age/exposure/maintenance/water produce coherent damage fields.
- [ ] **P5-03 Façade damage and boarded openings.** Acceptance: geometry/collision agree; intact and ruined variants.
- [ ] **P5-04 Partial collapse rules.** Acceptance: plausible support and intentionally blocked routes; no floating debris.
- [ ] **P5-05 Abandoned infrastructure.** Acceptance: closures, rust, empty stations and disconnected utilities match history.
- [ ] **P5-06 Vegetation reclamation.** Acceptance: growth on neglected surfaces, courtyards and rail lines.
- [ ] **P5-07 Prop grammar.** Acceptance: signs, pipes, cables, debris, benches and fences reflect era/function.
- [ ] **P5-08 Gray pixel art style guide.** Acceptance: palette, texture scale, contrast, reference screenshots and provenance.
- [ ] **P5-09 Procedural surface textures.** Acceptance: concrete stains, patches, rust, peeling paint; atlases bounded.
- [ ] **P5-10 Day/night, overcast and fog.** Acceptance: consistent local weather and lighting; transitions tested.
- [ ] **P5-11 Rain, wetness and particles.** Acceptance: performance budget, no invisible geometry, low-motion option.
- [ ] **P5-12 Acoustics and spatial ambience.** Acceptance: interior/exterior transitions, reverb, occlusion, audio controls.
- [ ] **P5-13 Atmosphere and accessibility review.** Acceptance: fixed-seed screenshot/route review; legibility and performance.

## P6 — Connected world

- [ ] **P6-01 Versioned wire protocol.** Acceptance: typed bounded frames, size limits and reject mismatched world/version.
- [ ] **P6-02 Identity keypair and challenge.** Acceptance: local identity export/import; impersonation test.
- [ ] **P6-03 Native node lifecycle.** Acceptance: start/stop, health, config, no secret defaults.
- [ ] **P6-04 Multi-bootstrap discovery.** Acceptance: independent endpoints, expiring leases, no mandatory hostname.
- [ ] **P6-05 Signaling and ICE.** Acceptance: automatic offer/answer, STUN, self-hosted TURN, failure feedback.
- [ ] **P6-06 TURN-only and relay fallback.** Acceptance: real browsers on different networks; reconnect when direct path fails.
- [ ] **P6-07 Interest management/AOI.** Acceptance: bounded peer subscriptions by cell, neighbor transition tests.
- [ ] **P6-08 Realtime pose channel.** Acceptance: sequence, interpolation, timeout, malformed/oversize rejection.
- [ ] **P6-09 Reliable interaction channel.** Acceptance: control messages deduplicated and ordered where required.
- [ ] **P6-10 Region handover and reconnect.** Acceptance: preserve identity/state on node/peer loss.
- [ ] **P6-11 Peer/resource quotas.** Acceptance: rate limiting and backpressure; hostile flood fixture.
- [ ] **P6-12 Privacy settings.** Acceptance: relay-only choice, explicit IP exposure explanation, no default telemetry.
- [ ] **P6-13 Local mute/block/moderation.** Acceptance: abuse controls work without central account.
- [ ] **P6-14 Independent federation integration.** Acceptance: three operators and two bootstrap choices; failure of one tested.
- [ ] **P6-15 Network bandwidth/latency profiling.** Acceptance: 50-peer hotspot, loss/jitter/relay metrics and documented topology.

## P7 — Persistence

- [ ] **P7-01 Canonical durable event schema.** Acceptance: author/counter/dependencies/type/region/hash/signature validation.
- [ ] **P7-02 Allowed edit semantics.** Acceptance: markers, notes and limited cosmetic actions; authorization rules.
- [ ] **P7-03 Conflict resolution.** Acceptance: deterministic merge for independent edits, deletes and concurrent same-author fields.
- [ ] **P7-04 Signed operations and replay limits.** Acceptance: invalid, duplicated, reordered and stale events tested.
- [ ] **P7-05 Local outbox and IndexedDB.** Acceptance: offline writes survive refresh; pending/conflicted UI.
- [ ] **P7-06 Node storage adapter.** Acceptance: transactional durable writes, crash/restart tests.
- [ ] **P7-07 Region log and content-addressed snapshots.** Acceptance: verify hashes and schema; restore from snapshot plus tail.
- [ ] **P7-08 Anti-entropy protocol.** Acceptance: bounded exchange of summaries/missing ops; reconnect convergence.
- [ ] **P7-09 Replica discovery and acknowledgments.** Acceptance: three operators store same allowed events; degraded state visible.
- [ ] **P7-10 Network partition tests.** Acceptance: random partitions and shuffled delivery converge without claiming simultaneous presence.
- [ ] **P7-11 Retention/tombstone policy.** Acceptance: deterministic deletion behavior; limitations documented.
- [ ] **P7-12 Backup/export/restore.** Acceptance: clean node recovery from tested exports; no secret material.
- [ ] **P7-13 Malformed input and resource abuse.** Acceptance: fuzz parsers, storage quotas, untrusted text escaping.
- [ ] **P7-14 Recovery and trust UX.** Acceptance: lost keys, operator selection and explicit non-guarantees documented.

## P8 — Exploration game

- [ ] **P8-01 Arrival and atmosphere.** Acceptance: brief playable opening, no forced account or tutorial wall.
- [ ] **P8-02 Exploration goals and atlas.** Acceptance: landmarks discovered by location, progress independent of grind.
- [ ] **P8-03 Historical evidence generation.** Acceptance: records drawn from real event graph, dates and places consistent.
- [ ] **P8-04 Map and route recording.** Acceptance: discoverable map layers, route markers, no omniscient mandatory waypoint.
- [ ] **P8-05 Interactable doors/ladders/notes.** Acceptance: state and collision consistent; clear affordances.
- [ ] **P8-06 Field notebook.** Acceptance: record discovered locations, local export and shared opt-in notes.
- [ ] **P8-07 Cooperative discovery.** Acceptance: meet another player, exchange marker and follow route.
- [ ] **P8-08 Personalization without economy.** Acceptance: noncompetitive identity/avatar options and privacy.
- [ ] **P8-09 World recovery and navigation.** Acceptance: stuck recovery, safe spawn, intentional barriers legible.
- [ ] **P8-10 Accessibility/settings.** Acceptance: remap, FOV, volume, contrast, reduced motion, touch and keyboard.
- [ ] **P8-11 Onboarding and usability.** Acceptance: new user enters, explores, connects and understands persistence without console.
- [ ] **P8-12 Thirty-minute curated test route.** Acceptance: diverse districts, interiors and evidence with no required debug mode.

## P9 — Release

- [ ] **P9-01 Reproducible build and release manifests.** Acceptance: pinned dependencies, wasm/native build hashes and artifacts.
- [ ] **P9-02 Cross-browser compatibility.** Acceptance: desktop and mobile matrix with documented minimums/fallbacks.
- [ ] **P9-03 Generator regression matrix.** Acceptance: x86_64/ARM64/WASM, varied seeds and exploration order.
- [ ] **P9-04 Performance gate.** Acceptance: reference FPS/frame-time/memory/cold-load measurements and budget report.
- [ ] **P9-05 Load testing.** Acceptance: 1000 simulated users region-distributed, 50 hotspot, resource and bandwidth graphs.
- [ ] **P9-06 Real-network beta.** Acceptance: ten real browser users, different networks, TURN and node loss.
- [ ] **P9-07 Security review.** Acceptance: auth, parser, resource limits, privacy, dependency and threat-model checklist.
- [ ] **P9-08 Node deployment package.** Acceptance: Linux amd64/arm64, Docker Compose, TLS/relay config and independent install.
- [ ] **P9-09 Upgrade/rollback and world migration.** Acceptance: version mismatch and rollback tested; no silent world reset.
- [ ] **P9-10 Disaster recovery.** Acceptance: snapshot restore and operator failure drill with documented recovery limits.
- [ ] **P9-11 Asset/license audit.** Acceptance: every third-party asset/dependency provenance, owner license selection.
- [ ] **P9-12 Documentation and accessibility acceptance.** Acceptance: user/node/developer guides, known limitations and controls.
- [ ] **P9-13 Release candidate review.** Acceptance: owner accepts art, scope, performance and network evidence.
- [ ] **P9-14 1.0 tag and release.** Acceptance: signed/checksummed artifacts, changelog, published support matrix; production deployment separately approved.

