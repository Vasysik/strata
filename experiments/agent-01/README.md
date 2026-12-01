# A01 C1 deterministic core (experimental)

P0-02/05/06/07/08, P1-02 parity spike; no acceptance claimed. This supersedes the earlier A01 80-byte manifest and proposes reconciliation with A00 #22 (C0 136 bytes). No root workspace or other agent files changed; C1 requires A00/owner review and independent cross-target evidence. Not a released format.

## Single candidate: C1 (152 bytes)
Fixed-width LE; no padding, maps, floats, host sizes, or trailing bytes. H(domain,payload)=SHA-256(ASCII domain || NUL || payload). No truncation for IDs.
- 0..4 STGM; 4..6 schema major 0; 6..8 schema minor 2; 8..10 protocol major 0; 10..12 protocol minor 0.
- 12..44 seed (all values valid); 44..76 nonzero immutable semantic generator digest (commits to version/artifact manifest, not GPU renderer).
- 76..84 min horizontal cm i64=-2^40; 84..92 max exclusive i64=2^40; 92..96 region u32=409600; 96..100 chunk u32=6400.
- 100..104 final epoch i32 (year); 104..136 nonzero parameter digest; 136..152 nonzero explicit namespace (16 opaque bytes).
- Parameters commitment H("STRATA/params/C1", exact canonical parameter bytes, 1..65536 bytes). This is only the byte commitment, not the typed parameter schema. Verify generator and parameters against actual local artifacts before generating. Fixture parameters [1,0,0,0] and generator bytes 32..63 are dev-only. Production parameter schema and artifact manifest pending review; do not generate a production world using arbitrary opaque parameters.
- WorldId H("STRATA/world/C1", exact 152 bytes). Older 80 and 136-byte experiments fail length validation; no automatic migration or network compatibility. Changes in namespace, seed, generator, epoch or parameter bytes change world identity.
- x east, y up, z south; horizontal [-2^40,2^40) cm and vertical [-2^24,2^24) cm; checked translation and i128 widened arithmetic, nearest ties-to-even rounding for scaled centimeters. Region 4096m, chunk 64m (64x64 per region), half-open cells, Euclidean div/rem, outer cells clipped at domain.
- Region/Chunk ID H("STRATA/region/C1" or "STRATA/chunk/C1", WorldId || ix:i64 || iz:i64). Edge ID H("STRATA/edge/C1", WorldId || min(RegionId A,B) || max(A,B)), reject non-cardinal neighbors and invalid grid.
- Semantic payload = WorldId || stage:u16 || parent:32 || key_len:u32 || canonical semantic key (1..4096 bytes). Object ID H("STRATA/object/C1", payload). Sample H("STRATA/sample/C1", payload || draw:u64 || attempt:u32), first 8 bytes interpreted LE; attempt 0 for direct sample. Bounded draw uses rejection threshold 2^64 mod bound, independent retry counter (max 1024, explicit error, no biased fallback). Not a secret RNG.
- Stage candidate: 1 nature, 2 history, 3 architecture, 4 decay, 5 gameplay; unknown and zero rejected. Parent and per-stage canonical key schemas still require agreement; duplicate object keys rejected by owning generator/registry, not by stateless hash primitive. Fixture key = global x:i64 || z:i64 || semantic slot:u64, parent region ID; no traversal or mesh order.
- A00's C0 oracle remains an independent historical proposal; A01 C1 is a single replacement candidate, not an additional production protocol.

## Run and CI
From experiments/agent-01 with Rust 1.85.1, Python and Node. First lock bootstrap (one time only, no hand-written checksums):
    cargo generate-lockfile
Commit Cargo.lock. Subsequent CI must use:
    bash scripts/check.sh
Script checks independent golden bytes, rustfmt, clippy, workspace tests, native vectors, actual Node WebAssembly instantiation/exports and bytes equal native/golden. Run on x86_64 and native ARM64; compare fixture SHA-256 across runners. No workflow edits from A01; A11 owns runner integration. If rustfmt fails, use cargo fmt --all and commit actual formatting. Do not mask failures or claim a build from a baseline prototype job. WASM pointer/len ABI is fixture-only (<=8192 bytes), not a production semantic-to-mesh API.

## Production integration plan (blocked until contract acceptance)
Move manifest/WorldId/commitment to strata-core, checked coordinates and key math to strata-math, region/chunk/edge and world semantic interfaces to strata-world, parity wrapper to strata-web. Single root workspace, single Cargo.lock, no copied implementations; keep independent oracle as regression test and retire experimental Rust paths after equivalent production coverage. A00 approves field/stage/key/parameter schema; A11 supplies actual lock/format/lint/native/WASM/ARM64 results; A02/A10 agree typed byte ABI. No prototype, deployment or common backlog changes. Rollback by reverting the C1 experiment (no released world exists).

Local evidence: independently calculated golden vectors using Python hashlib/struct; Rust/Cargo absent, DNS unavailable, no Rust/native/WASM/ARM64 execution or lock generation claimed. sha2 0.10.9 (RustCrypto, MIT OR Apache-2.0), pinned direct dependency; actual transitive resolution/audit pending.
