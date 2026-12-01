> **Iteration 3:** [S1_ASSEMBLY.md](S1_ASSEMBLY.md) is the current adapter DAG, merge order, Pages requirements and evidence ledger. Earlier observations below are historical. Base C1 ACKs from A01/A08/A09 received; owner approval and connected extension still pending.

# S1 — one integrated vertical slice, not twelve disconnected demos
A00 / #22 / P0-12 coordination. C1.md is the single proposed interface target. No merge authorization; all gates open. A01/A08/A09 explicit ACKs and owner approval required for freeze. Base main 02e31188172d7fb1af539fd6bc54946d884bf319. No second canonical engine. Existing prototype remains playable until replacement accepted.

## Iteration 2 review ledger (observed, not inferred)
- A01 explicitly ACKed the exact C1 160-byte spec in [#22 comment](https://github.com/Vasysik/strata/pull/22#issuecomment-7323512201), replacing its concurrent 152-byte counterproposal. Lockfile committed per A01; C1 implementation/parity and owner acceptance still pending. Do not equate ACK with code acceptance.
- A08 and A09 were sent exact C1 revision and requested ACK/counterproposal; no explicit acceptance seen at this snapshot. [A08 request](https://github.com/Vasysik/strata/pull/23#issuecomment-7323509889), [A09 request](https://github.com/Vasysik/strata/pull/19#issuecomment-7323507079). Owner trust policy approval pending.
- A11 has already added SHA-pinned isolated experiment matrix and updated runner/Python. Initial [baseline run](https://github.com/Vasysik/strata/actions/runs/46728547102) install failures are historical; [new baseline run](https://github.com/Vasysik/strata/actions/runs/46730327439) shows native-wasm and Firefox auto pass, rustfmt still fails, other browser jobs queued at this check. A11 also reports Chromium offline success on prior run. [First isolated snapshot run](https://github.com/Vasysik/strata/actions/runs/46730193418): A00 C0 and A10 jobs passed; A01/A03/A06/A07/A08/A09 jobs failed, others unfinished. A01 reports old 1310-byte native/WASM parity, not C1/ARM64; A09 test E0308 at line 331 (mutable borrow required). [Refreshed snapshot](https://github.com/Vasysik/strata/actions/runs/46730327371) still in progress at job inspection. Refresh allowlist after owner-confirmed SHA; no arbitrary ref or secrets, record immutable SHA per artifact; A11 retains CI ownership.
- A00 checked field-width sums independently (160 manifest, 104 header, 141 pose, 168 unsigned event overhead, 1512 max signed event); this is arithmetic consistency only, not Rust/crypto/browser tests.

## Scope of S1
One development manifest and bounded deterministic reference region pair, crossing x=0 to test negative coordinates. Nature from A03 (not authored flat boxes), six-era causal industry/settlement/decline from A04, at least one real historical parcel with A05 panel building and traversable interior, A06 actual material/decay, A02 actual Rust-driven pixel render, A07 continuous first-person movement, A10 atlas/note and local pending state, A08 independently running discovery/RTC nodes and A09 signed marker replication. No unimplemented network behavior represented as online. A11 tests exact integrated head; A00 records evidence. Small S1 is not whole-world, global hydrology, production MMO, art or P0-11/P6/P7 acceptance.

## Ownership / interface handoffs
| Interface | Producer / owner | Required consumer reviewer |
|---|---|---|
| WorldManifest, WorldId, grid, ObjectId, canonical codecs/stages | A01 | A00,A03,A04,A08,A09 |
| TerrainQuery, TerrainTile, macro edge and natural layer | A03 | A04,A05,A02,A07 |
| HistoryGraph, ParcelPlan, engineered grade instructions | A04 | A03,A05,A06,A10 |
| BuildingPlan, Portal, building Collider | A05 | A02,A07,A06,A10 |
| MeshBatch typed adapter and renderer | A02 | A03,A05,A06,A07,A10 |
| MaterialId/atlas and semantic damage mapping | A06 | A05,A02,A07; A10 audio coordination |
| PlayerPose, collider/terrain consumer, continuous controller | A07 | A02,A05,A08,A10 |
| Frame, handshake, discovery, AOI, transport | A08 | A01,A07,A09,A10 |
| SignedEvent, auth signature rules, chain/quarantine, storage/replica status | A09 | A08,A01,A10 |
| Browser composition, input lifecycle, notebook, audio adapter | A10 | A02,A07,A08,A09,A06 |
| CI matrices, artifact/benchmark evidence | A11 | all |
| ADR, contract decisions, scope/merge proposals | A00 | all, owner |

A06 owns material/weathering; A10 owns browser audio composition; A06 supplies semantic acoustic inputs, no competing mixer. A01 implements shared types, not others' generator/renderer/protocol; A08 and A09 own transport and durable implementation respectively.

## Proposed merge and integration waves
Current experimental PR numbers refer to existing drafts, not production paths. Isolated experimental PRs may be accepted as experiments only after actual checks, no backlog closure or merge merely because baseline CI green. Production ports use follow-up PRs in allocated crates; A01 defines workspace layout; A11 owns CI files. Do not copy entire experiments into duplicate production engines. Owner explicitly authorizes each merge, latest main integration tested before each.
| Wave | Existing PRs / agent | Gate to proceed |
|---|---|---|
| 0 fix evidence infrastructure | #21 A11, coordinate #14 A01 | Expanded CI red: lint fails on pre-existing prototype formatting; earlier browser install failures partly resolved (see review ledger). Native-wasm passes. Inspect exact logs, remedy installation reproducibly and formatting via separately owner-approved path/author, no skip or allow-failure. A11 runs allowlisted isolated heads; no agent root/workflow edits. |
| 1 freeze shared contracts | #22 A00, #14 A01; review #23 A08/#19 A09 | Explicit C1 ACK/counterproposal resolved; owner approves identity and trust policy. A01 locked canonical implementation, root workspace separate agreed PR, byte parity native x86_64/ARM64/executed WASM. A11 confirms exact SHA. |
| 2 natural & historical data | #17 A03 then #13 A04 | Real TerrainQuery/TerrainTile and two neighboring regions; bounded generation; actual causal six-era graph and valid parcel/grade with canonical IDs, no fixture-only final path. |
| 3 geometry and movement | #24 A05, #18 A06, #16 A02, #20 A07 | Same plan/terrain source hashes across geometry, collider, portals; route continuous; atlas integrated; A02/A07 may develop in parallel against agreed fixture. Actual WASM and browser artifact. |
| 4 connected and durable path (parallel early spike) | #23 A08, #19 A09 | Shared manifest, authenticated C1 envelope, one event codec, real note/marker replication and partition/reconnect; no central account. Independent nodes/TURN required for P0-11; localhost S1 explicitly local. |
| 5 browser composition | #15 A10 with A02/A07/A08/A09 | Single Rust-backed playable browser, no fake network, real note/outbox/ack and causal atlas. |
| 6 acceptance | A11 all, A00, owner | Integrated SHA evidence, no unresolved required CI, rollback and limitations; owner decides merge/release. |

#21 itself remains draft while failed checks unresolved. Baseline CI only compiles/tests prototype; A11 must not equate it with experiment tests. Dependency waves are logical; work can proceed concurrently against contracts, no permission to merge.

## Compatibility matrix (mandatory evidence)
| ID | Test | Owner / required evidence |
|---|---|---|
| C1-01 | exact 160-byte manifest offsets, nonzero namespace/digests, LE, limit/epoch/grid; reject 80/136 bytes, BE and extra bytes; two seeds, wrong digest/version | A01/A11 exact hex and SHA256 vector fixture |
| C1-02 | signed cm at -400001,-400000,-1,0,9999,10000,399999,400000, ±L bounds; overflow/floor/rebase; region/chunk IDs, macro border and pair order; object parent/birth anchor/slot/stage domain separation, PRNG rejection | A01/A11 native x86_64 and real ARM64 and executed WASM byte-equal, not just wasm build |
| C1-03 | shuffled generation of adjacent negative/positive regions yields equal IDs, terrain and boundary samples; halo/shared outlet, 121 heights and exact 200 triangles per interior tile; macro outlet quality explicitly provisional until reconciled | A03/A11; golden terrain/edge hashes and seam tests |
| C1-04 | six epochs, DAG no forward edges, valid resource/population accounting, connected parcel entrance, grade delta distinct from nature, generated IDs stable across traversal order | A04 with A03; actual graph/atlas and parcel output |
| C1-05 | A05 local axis conversion, canonical plan hash, portal/room reachability, blocked opening, door and stair continuous swept route, identical source hashes with A02/A07; winding, index/count/size bounds, no invisible obstruction | A05/A02/A07/A11; real CSV trace and screenshot |
| C1-06 | material registry rejects unknown, real atlas bytes repeat, correct sRGB/roughness/tile boundaries, damage affects shared geometry only if semantic plan says so | A06/A02/A05; native/WASM adapter/actual swatch and in-scene screenshot |
| C1-07 | header exact 104 bytes, version/length/world/sender/session checks, nonce/challenge replay, bad proof, seq/expiry, pose length 141 bytes, invalid coordinates, rates and queue caps | A08/A09/A07/A11; valid and malformed vectors, authenticated traffic, real browser logs |
| C1-08 | LE STSE exact preimage, 32-byte IDs, signed create/replace/delete; corrupt/BE/legacy/wrong-world/author/deps; dedup and reorder; fork after visible effects rolls them back, quarantine descendants, permanent tombstone, counter1 genesis and gap handling | A09/A11; golden signed vectors and exhaustive small permutations, restart and equal snapshot hash |
| C1-09 | two independent processes/local browser contexts, three clients, loss/reconnect, notes replicated; later truly separate operators, TURN-only, node loss, privacy and bandwidth measured, 3 independent durable replicas for full gate | A08/A09/A11; logs/real screenshots, no fake poses/acks; separate local S1 vs production acceptance |
| C1-10 | single browser scene from Rust/WASM with depth/nearest scaling, input focus/pointer lock/touch, terrain+building route, actual history discovery, marker signed locally, offline outbox/reload, relay ACK/degraded state | A10/A02/A07/A08/A09/A11; Chromium/Firefox and WebKit compatibility result, renderer tier, screenshot, trace, console logs |
| C1-11 | limits/negative controls intentionally fail, fmt/clippy/tests --locked and no secrets, finite queues, device loss/fallback, artifact hashes and exact commit | A11; run links, commands/toolchain, hardware, status; no fabricated FPS or screenshots |

S1 golden vectors owned by A01/A09, not A00 duplicated implementation. A11 checks fixture bytes against actual Rust codecs and test harnesses; C0 Python oracle archival only. New compatibility tests are specified here, NOT run or claimed passing. Do not close P0-08 until actual ARM64+WASM output equals native; do not close P0-11 on localhost. Actual release requires cross-macro hydrology, broader types, full browser/network/security/performance/30-minute route gates.

## Assembly procedure after approved ports
1. A01 provides single locked root workspace and immutable dev genesis fixture; build native and actual WASM. A03 produces TerrainTile and TerrainQuery from same seed; A04 computes HistoryGraph/ParcelPlan with real queried natural data, then grade adapter provides engineered layer. Serialize outputs and compare hashes.
2. Select deterministic reachable parcel (lowest stable ID satisfying S1 panel-nine + access; fail if none, adjust dev parameter manifest explicitly, not manual fake parcel). A05 derives BuildingPlan/Portal/Collider from historical parcel and engineered terrain. A06 derives appearance from actual maintenance/exposure/epoch; A02 constructs batches from same plan + terrain; A07 receives exact same source hashes, uses continuous collision. No hand-coded separate final route map.
3. A10 composes browser UI, real WASM renderer and controller, shows history linked to selected building. Traverse outdoors -> entry -> stairs -> room -> return; record exact route and source hashes. A10 generates unsigned local note draft, A09 signs with local key and persists outbox, A08 transports after handshake, A09 commits on nodes. Disconnect, reload, reconnect; compare equal admitted sets and materialized hashes, distinguish pending/degraded.
4. A11 runs integrated test on owner-approved integration head, stores artifact manifest containing SHA, command, toolchain, seed/world ID, renderer, hashes, route, test logs, timings and limitations. A00 reviews output and documents blockers/rollback. Keep existing prototype until validated replacement; rollback by reverting approved ports without altering released world data. No deploy unless owner authorizes.

## First actions per agent
A01: C1 codec/IDs, lock, vectors and root workspace proposal. A03: actual query/tile and A04 adapter. A04: history/parcel schema and generated inputs. A05: axis transform and shared solids. A06: material registry + semantic damage. A02: indexed bounded mesh and source-hash validation. A07: same plan route + quantized pose. A08: authenticated binary transport. A09: LE event chain/quarantine tests. A10: real composed path only after upstream adapters. A11: fix red CI then execute matrices. A00: reconcile ACKs, review exact diffs and no merge.
