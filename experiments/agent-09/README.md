# A09 C1 signed regional log (candidate, not production)

Issue #8, PR #19. P7-01..04, P7-06..08, P7-10..13 partial spike; P7-05 native outbox reference only; P0-12/P6-02 input. Base 02e31188172d7fb1af539fd6bc54946d884bf319. Contract: A00 #22, C1 sections 1/2/4; A01 #14 manifest fixture WorldId 921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e. Owner freeze pending.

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

Actual Cargo-generated lockfile from A11 artifact [15532138955](https://github.com/Vasysik/strata/actions/runs/46730193418/artifacts/15532138955); exact 13604 bytes, Git blob f27bc6ef49da53d13407ceef134b86e969d1f781, SHA256 bdeb0147edb33dff6bbf2f2a8c7e318d0d6115fb00cfe41c9c1a06f0c373daca. Dependencies unchanged. Previous [job](https://github.com/Vasysik/strata/actions/runs/46730327371/job/142939595418) compiled library but test build failed four E0308 (immutable instead of mutable destination). New tests use mutable receiver sync_from and preserve 720 permutations. Old A09E tests superseded by C1 equivalents. Local Cargo/rustfmt/rustc unavailable and direct GitHub DNS fails. New code and formatting are not yet CI verified. Do not equate baseline CI with A09.

## Wire / identity

Exact C1 STSE unsigned body: magic 4, schema u16=1, reserved u16=0, world 32, region two i64, author 32, counter u64, prev 32, object 32, kind u8, op u8, dep_count u16, sorted unique dependency IDs 32 each, payload_len u32, payload. All integers LE. Fixed 168 bytes; 64-byte Ed25519 signature follows; maximum 1512 bytes. Domain-separated preimage ASCII STRATA/event-sign/C1 plus NUL plus body. EventId SHA256(STRATA/event-id/C1 plus NUL plus body). Create object ID SHA256(STRATA/trace/C1 plus NUL plus world,region,author,kind,counter). Create payload global i64 x/y/z and u16 length UTF8; replace text only; delete empty. No control characters. Position immutable, validated against region and trusted manifest limits. Use A01's validated WorldId/L/V (no new genesis parser); tests use fixture WorldId and explicit valid bounds, integration adapter pending. No A09E fallback or silent migration. Golden frame independently generated with Python cryptography Ed25519 and hashlib; Rust assertion pending.

## State / replication

Counter scoped to world/region/author. Counter 1 prev zero; subsequent prev references same author counter-1. Missing refs pending, invalid refs inert; mutation requires create and current latest mutation deps (one if same). Fork evidence retained; all variants and higher counters quarantined, recompute view and roll back suffix effects. Delete terminal in valid history. No wall clock. Independent author data never overwrites another author. Same EventId with distinct valid signatures is not a semantic fork: choose lexicographically smallest full signed frame; proposal for A00 review since C1 does not define alternate signature representation. Full paginated reconciliation rechecks frames even for known IDs to reconcile this case; ID-only missing exchange is insufficient for exact signed-frame snapshot convergence. Transport extension to compare signed-frame digests is pending. Sync is in-process bounded-page exchange, not real network. Verify requested ID against decoded ID. Partial sync on quota error is explicit, do not claim atomic batch. Same admitted set including representative signed frames gives same snapshot; saturation can yield divergent accepted sets.

Snapshots STS1/version/world/region/count, sorted ID + u16 frame length + signed frame, domain-separated SHA256 trailer; external content address separate domain. Restore revalidates every signature, ID, ordering, scope and quota; reconstruct statuses including quarantine. Snapshot integrity does not prove completeness. No tail compaction yet. Single writer private trusted directory, Linux local filesystem: file fsync, atomic rename, directory fsync. No symlink protection, no concurrent writers or actual power-loss proof. On I/O error reload before retry. Backup committed snapshot, verify trusted content hash separately, restore and resync. Keep old payloads and tombstones; no promise of physical erasure.

## Outbox / trust

Native reference queue stores exact signed bytes via same snapshot codec, persists before acknowledgment and survives restart. Bounded batch, retries unchanged, removal only via explicit acknowledge_durable API after caller authenticates operator and verifies durable receipt. This API does not authenticate receipts itself; do not wire it to raw transport ACK. A10 must store signing key/counter/prev and signed queue transactionally in IndexedDB (not implemented here), distinguish queued/pending/applied/quarantined/durably persisted/replicated, avoid resigning same counter after refresh. A08 owns challenge/transport and authenticated ACK envelope; no second transport. Test keys only deterministic fixtures. Production key generation/export/import/recovery/revocation not implemented.

## Resource envelope / risks

Payload <=1024, deps <=8, frame <=1512, regional events <=4096, per-author events <=256 (pending/evidence included), page <=64. Snapshot cap 128+4096*(32+2+1512) bytes; staging copy and memory allocations additional. Full checkpoint rewrite O(n), rebuild view O(n log n); not production storage throughput. Crypto costs CPU; transport/session/rate/global disk bounds pending. No automatic GC, no guarantee at saturation. Sybil, malicious operator omission, signature-valid forks, lost keys, lost replicas and moderation remain distinct risks. Fork safety trades availability for evidence; recovery requires new identity or approved policy. Notes are public plaintext; browser uses textContent, never innerHTML. No global consensus, no real three-operator proof, no exclusive resource authority.

## Demonstration / integration

Tests model three isolated replicas, late fork rollback, reorder, duplicates and all 720 permutations; restart with a torn staging file, backup and corruption; native outbox restart, durable receipt, quotas, impersonation, invalid refs and bounds. Not a real network or browser demo. After A11 runs exact SHA and formats/lints, request A00/A01/A08 cross-crate validation; only then migrate into assigned production crates without duplicate codec, implement transactional snapshot+tail and A10 IndexedDB. No main/CI/root files modified; no backlog closure. Rollback discard experiment branch; no production data migration.
