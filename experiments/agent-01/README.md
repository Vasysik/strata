# A01 canonical core: A00 C1 candidate

P0-02/05/06/07/08, P1-02 parity spike; no acceptance claimed. Implements exact canonical identity portion of [A00 C1](https://github.com/Vasysik/strata/blob/79491a9b46481f95a2357a8bc7c33162e0280845/docs/coordination/C1.md); A01 ACK posted on #22. All older 80/136/152-byte experiments rejected; no auto-conversion. Only this experimental Rust implementation; root workspace awaits acceptance.

- 160-byte STRATAC1 manifest, schema/protocol 1.0, nonzero 16-byte namespace, seed, immutable generator digest and parameter digest, L/V bounds, fixed region 400000 cm and chunk 10000 cm, final epoch ordinal, generator revision. Both commitments use raw SHA-256 of exact published documents; verify bytes before generation. The fixture documents are the ASCII strings fixture-generator-v1 and fixture-parameters-v1 (no newline), not production manifests. Typed release parameter/artifact schemas and calendar mapping remain open.
- WorldId H("STRATA/world/C1", exact manifest); H(domain,body)=SHA256(domain || NUL || body). Region, chunk and macro IDs and adjacent cardinal edge IDs follow A00 C1. Grid validation uses manifest bounds, including partial cells.
- x east, y up, z south; signed cm, [-L,L) and [-V,V), checked translations, widened floor arithmetic and Euclidean splits. No float or host sizes in canonical bytes.
- Object ID H("STRATA/object/C1", world || stage:u32 || parent:32 || anchor x,y,z:i64 || birth epoch:u32 || slot:u64). Stages 1..13 exactly A00 registry; visual stage is excluded from canonical ID API. Parent lineage/root validity and unique semantic slots must be checked by owning producer; no stateful registry here.
- Sample H("STRATA/sample/C1", ObjectId || draw index:u64), first 8 LE. Bounded sampling rejects values >= floor(2^64/n)*n in u128; checked draw advance returns accepted index for caller to consume. Separate object slots are independent substreams.
- Golden fixture includes raw manifest and world ID plus 10 region/chunk/object/sample cases. Development namespace only.

## Reproduce
From experiments/agent-01, Rust 1.85.1, Python and Node:
    bash scripts/check.sh
Committed Cargo.lock is extracted unchanged from A11 artifact 15530524696 of run 46730193418; ZIP SHA256 782013a3f81f6d3bde8878f88422aa8a3e12a7b554553bdab91394c79654e2d2, lock SHA256 d77d38b2cbfe98e31b77c4c4d32479f2cc5a23a99461883e1cee9b4f837f7569. Dependency manifests unchanged since 916588b. All builds use --locked. Toolchain pinned. A11 matrix on x86_64 and native ARM64 must run fmt, clippy, unit tests, native build, Python oracle and actual WASM invocation; compare output bytes not just compilation. WASM pointer/len ABI is bounded fixture-only, not production mesh API. sha2 0.10.9 (MIT OR Apache-2.0); transitive license/security audit pending.

Evidence: previous 80-byte snapshot 916588b passed 5 tests, native build, clippy and real WASM parity 1310 bytes on x86_64 A11 run 46730193418; fmt and missing committed lock failed. Those results do not prove C1. C1 golden values independently calculated using Python hashlib/struct; C1 Rust/ARM64/WASM and formatting need current-SHA CI. Local Rust unavailable.

## Production integration (after acceptance)
Move manifest/WorldId/commitment to strata-core, checked coordinates and sampling arithmetic to strata-math, grid/semantic IDs to strata-world, WASM interface to strata-web. Single root workspace and one lock; no copied Rust implementations. A00 retains independent review/oracle; shared records, parameter schema and visual-only sampling require follow-up. A11 owns CI workflows. No prototype, common docs/backlog or deployment changed. Rollback by reverting isolated experiment. Keep draft until exact-SHA gates and owner approval.
