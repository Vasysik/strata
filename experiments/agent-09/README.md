# A09 C1 signed regional log (candidate, not production)

Issue #8, PR #19. P7-01..04, P7-06..08, P7-10..13 partial spike; P7-05 native and browser outbox candidates (browser runtime unverified); P0-12/P6-02 input. Base 02e31188172d7fb1af539fd6bc54946d884bf319. Contract: A00 #22, C1 sections 1/2/4; A01 #14 manifest fixture WorldId 921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e. Owner freeze pending.

## Reproduce (Linux, Rust stable)

```sh
cd experiments/agent-09
cargo fmt --all -- --check
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked permutations_and_partition -- --nocapture
cargo test --locked restart_and_corruption
cargo test --locked offline_queue_restart_and_durable_receipt
```

Actual Cargo-generated lockfile from A11 artifact [15532138955](https://github.com/Vasysik/strata/actions/runs/46730193418/artifacts/15532138955); exact 13604 bytes, Git blob f27bc6ef49da53d13407ceef134b86e969d1f781, SHA256 bdeb0147edb33dff6bbf2f2a8c7e318d0d6115fb00cfe41c9c1a06f0c373daca. This is the historical lock for the standalone C1 experiment. Iteration 3 imports three real A01 Git crates pinned to ff52de49edebed3e8cd11b0cee07275db1cb7b6a; the historical lock was stale. Iteration 4 commits the exact Cargo-generated diagnostic-Cargo.lock from A11 artifact 15537122472 (14320 bytes; SHA256 4aa19636c013e58acfdad2358d42de18ca2d17b9123a0630a4ffe1f1e9f849a2; Git blob 9b94acc4c7ed73aa39acce0185ea72b864682a9e). The previous failed locked gate remains failed; rerun strict checks on the new head. Previous [job](https://github.com/Vasysik/strata/actions/runs/46730327371/job/142939595418) compiled library but test build failed four E0308 (immutable instead of mutable destination). New tests use mutable receiver sync_from and preserve 720 permutations. Old A09E tests superseded by C1 equivalents. Local Cargo/rustfmt/rustc unavailable and direct GitHub DNS fails. New code and formatting are not yet CI verified. Do not equate baseline CI with A09.

## Wire / identity

Exact C1 STSE unsigned body: magic 4, schema u16=1, reserved u16=0, world 32, region two i64, author 32, counter u64, prev 32, object 32, kind u8, op u8, dep_count u16, sorted unique dependency IDs 32 each, payload_len u32, payload. All integers LE. Fixed 168 bytes; 64-byte Ed25519 signature follows; maximum 1512 bytes. Domain-separated preimage ASCII STRATA/event-sign/C1 plus NUL plus body. EventId SHA256(STRATA/event-id/C1 plus NUL plus body). Create object ID SHA256(STRATA/trace/C1 plus NUL plus world,region,author,kind,counter). Create payload global i64 x/y/z and u16 length UTF8; replace text only; delete empty. No control characters. Position immutable, validated against region and trusted manifest limits. Use A01's validated WorldId/L/V (no new genesis parser); tests use fixture WorldId and explicit valid bounds, integration adapter pending. No A09E fallback or silent migration. Golden frame independently generated with Python cryptography Ed25519 and hashlib; Rust assertion pending.

## State / replication

Counter scoped to world/region/author. Counter 1 prev zero; subsequent prev references same author counter-1. Missing refs pending, invalid refs inert; mutation requires create and current latest mutation deps (one if same). Fork evidence retained; all variants and higher counters quarantined, recompute view and roll back suffix effects. Delete terminal in valid history. No wall clock. Independent author data never overwrites another author. Same EventId with distinct valid signatures is not a semantic fork: choose lexicographically smallest full signed frame; proposal for A00 review since C1 does not define alternate signature representation. Full paginated reconciliation rechecks frames even for known IDs to reconcile this case; ID-only missing exchange is insufficient for exact signed-frame snapshot convergence. Transport extension to compare signed-frame digests is pending. Sync is in-process bounded-page exchange, not real network. Verify requested ID against decoded ID. Partial sync on quota error is explicit, do not claim atomic batch. Same admitted set including representative signed frames gives same snapshot; saturation can yield divergent accepted sets.

Snapshots STS1/version/world/region/count, sorted ID + u16 frame length + signed frame, domain-separated SHA256 trailer; external content address separate domain. Restore revalidates every signature, ID, ordering, scope and quota; reconstruct statuses including quarantine. Snapshot integrity does not prove completeness. No tail compaction yet. Single writer private trusted directory, Linux local filesystem: file fsync, atomic rename, directory fsync. No symlink protection, no concurrent writers or actual power-loss proof. On I/O error reload before retry. Backup committed snapshot, verify trusted content hash separately, restore and resync. Keep old payloads and tombstones; no promise of physical erasure.

## Outbox / trust

Native reference queue stores exact signed bytes via same snapshot codec, persists before acknowledgment and survives restart. Bounded batch, retries unchanged, retention of signed evidence regardless of transport/commit state. The earlier hash-only acknowledgement/removal method is removed; A08 owns receipt authentication and separate status accounting. A10 must store signing key/counter/prev and signed queue transactionally in IndexedDB (not implemented here), distinguish queued/pending/applied/quarantined/durably persisted/replicated, avoid resigning same counter after refresh. A08 owns challenge/transport and authenticated ACK envelope; no second transport. Test keys only deterministic fixtures. Production key generation/export/import/recovery/revocation not implemented.

## Resource envelope / risks

Payload <=1024, deps <=8, frame <=1512, regional events <=4096, per-author events <=256 (pending/evidence included), page <=64. Snapshot cap 128+4096*(32+2+1512) bytes; staging copy and memory allocations additional. Full checkpoint rewrite O(n), rebuild view O(n log n); not production storage throughput. Crypto costs CPU; transport/session/rate/global disk bounds pending. No automatic GC, no guarantee at saturation. Sybil, malicious operator omission, signature-valid forks, lost keys, lost replicas and moderation remain distinct risks. Fork safety trades availability for evidence; recovery requires new identity or approved policy. Notes are public plaintext; browser uses textContent, never innerHTML. No global consensus, no real three-operator proof, no exclusive resource authority.

## Demonstration / integration

Tests model three isolated replicas, late fork rollback, reorder, duplicates and all 720 permutations; restart with a torn staging file, backup and corruption; native outbox restart, durable receipt, quotas, impersonation, invalid refs and bounds. Not a real network or browser demo. After A11 runs exact SHA and formats/lints, request A00/A01/A08 cross-crate validation; only then migrate into assigned production crates without duplicate codec, implement transactional snapshot+tail and A10 IndexedDB. No main/CI/root files modified; no backlog closure. Rollback discard experiment branch; no production data migration.

## Iteration 3: shared manifest, E1 storage boundary and browser outbox

The shared core is the exact A01 root crate revision ff52de49edebed3e8cd11b0cee07275db1cb7b6a. `decode_manifest`, `verified_manifest`, `Replica::from_manifest`, `Outbox::from_manifest` use A01 Manifest, WorldId, Vec3, RegionKey, Grid, commitment and domain_hash. No private identity parser. The actual S1 caller must supply the same externally verified 160-byte manifest as all components; the demonstration uses A01 dev fixture, not the integrated world.

A00 approved the minimum lexicographic strictly valid signed frame among variants of one unsigned EventId; distinct unsigned IDs for one scope/counter remain a fork, never a hash winner. The alternative signature fixture was independently generated with libsodium scalar basepoint and verified using Python cryptography Ed25519; Rust test not yet executed.

A09 explicitly ACKed A08 exact E1 proposal [7b39438](https://github.com/Vasysik/strata/blob/7b3943802decec98a193af6ff5b1ecf5d3b71bec/experiments/agent-08/SYNC-ACK-PROPOSAL.md) in #22 (comment 7324700371). It supersedes earlier A09 kind allocation. A00 approved the exact E1 layout in S1_INTEGRATION.md; owner trust policy and tests remain required; no E1 wire kinds enabled in A09. A08 owns the single envelope codec and session-bound receipt signing/verification.

Storage-side Rust methods, not wire formats:
- `inventory(after, expected)`: snapshot-pinned sorted page; if the snapshot changes, restart with empty page.
- `wants(entries)`: request absent ID or differing exact-frame digest (raw SHA256 from A01).
- `exact_frame(entry)`: return the exact requested signed bytes only.
- `durable_batch(path, entries)`: <=32 sorted IDs, verify frame digest and STSE scope/signature, stage writes, persist once, return Evidence::Persisted(Status) only for the exact stored signed variant after successful commit. ChangedVariant, Rejected, Quota are distinct. I/O failure yields no receipt. Reload before retry after ambiguous storage failure. This API does not sign receipts or establish network identity. A receipt is an authenticated storage assertion, not Byzantine proof or proof of physical/operator independence. Replicated means >=3 configured independent groups, each with valid matching receipt, not three sockets. Application status may roll back on a later fork.

Browser WASM ABI (synchronous, bounded input 2048 bytes, JS copies output before another call):
- op0: manifest[160] + region rx/rz LE i64, returns WorldId[32].
- op1: Ed25519 seed[32], returns public key[32].
- op2: seed[32], counter LE u64, prev[32], kind u8, position x/y/z LE i64, UTF8 text; returns exact signed STSE create frame.
- op3: STSE frame, returns EventId[32], author[32], counter LE u64, prev[32], object[32], kind u8, op u8.
- status 0 success, 1 format/scope, 2 resource, 3 signature/integrity. A10 can import EventCodec and IndexedOutbox from web/outbox.mjs. IndexedDB transaction atomically retains origin-local per-world/region signing seed, counter, prev, and all signed create frames, checks chain on read, retries exact bytes after reload. Local pending is queued locally, never a remote receipt. Capacity 256; no pruning or remote ACK deletion yet. Seed is accessible to same-origin code, not hardened/encrypted key storage; no secret logging. No claim of permanent browser durability. Replace/delete remain native, browser create only; identity across regions and hardened key management require review.

Reproduce on authorized Linux runner (Rust 1.85.1; actual new toolchain compatibility pending):
```sh
cd experiments/agent-09
cargo fmt --all -- --check
cargo test --locked
cargo clippy --locked --workspace --all-targets -- -D warnings
rustup target add wasm32-unknown-unknown
bash build-web.sh target/a09-web
python3 -m pip install playwright==1.51.0
python3 -m playwright install --with-deps chromium firefox
python3 web/smoke.py target/a09-web target/a09-evidence chromium
python3 web/smoke.py target/a09-web target/a09-evidence firefox
```
For manual diagnostic, serve target/a09-web via python3 -m http.server 8089 --bind 127.0.0.1 and open localhost:8089. Browser smoke asserts exact bytes after reload, counter serialization across tabs and corrupted signature rejection; records screenshots/evidence only on actual run. Network replication is not implemented by this diagnostic; replicated remains 0. No external service deploy.

CI evidence: [intermediate 4ff5c75](https://github.com/Vasysik/strata/actions/runs/46734094619/job/142953315475) 8/8 Rust tests passed including partitions, Clippy ran, fmt failed. Actual rustfmt diff applied. [Intermediate e99ec5f](https://github.com/Vasysik/strata/actions/runs/46737609755/job/142965652536) failed lock and fmt after dependency change; no new native or browser runtime result. Final SHA must receive a fresh strict A11 job. Preserve draft until exact-head proof.

## Iteration 4: lock, E1 evidence retention, authentication handoff

The actual generated lock is committed without checksum edits. A11 job 142974926477 resolved it with Cargo, after the strict checks failed; four observed rustfmt hunks applied. Pin unchanged A01 ff52de49edebed3e8cd11b0cee07275db1cb7b6a. Cargo warned wasip2 requires 1.87 when selected; strict native/WASM target checks on 1.85.1 must determine relevance, not waive MSRV.

A00's S1_INTEGRATION.md approves E1 7b39438 for implementation, not production activation. A08 owns the only envelope and session-bound signed RECEIPT codec. A09 returns exact-frame storage evidence after commit, exposes outbox inventory and exact_frame without any deletion based on a bare EventId. Independent-group replication cannot be asserted without authenticated matching receipts and configured group membership. The three-file test checks persisted equal-set evidence, rollback, replay/idempotence and restart only, not operator independence or actual network. Current browser stays pending/replicated=0.

A08 crypto handoff: EventCodec.signSessionProof(seed32, proof188) and verifySessionProof(author32, proof188, signature64). Rust ops 4 and 5, validated C1 domain/world/version/prover; A08 constructs expected proof preimage and owns challenge lifecycle/replay. No dependency on SubtleCrypto Ed25519. Native helper sign_session_proof/verify_session_proof same checks. This is not receipt signing or a second wire codec. Browser smoke exercises actual WASM proof signing and rejection of changed challenge alongside IDB reload/concurrent tabs. A08 staged integration must unify Cargo source IDs for shared A01 types (patch Git dependency to the same exact A01 checkout in staging, produce a real staged lock). No browser or new Rust test pass claimed before A11.
