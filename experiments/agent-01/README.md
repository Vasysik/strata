# A01 deterministic core (experimental)

Scope P0-02/05/06/07/08 and P1-02 parity spike; none accepted yet. A00 review required. This is not a second production engine or a released genesis. No shared files changed. The dev namespace must never be treated as production.

## Candidate encoding
Fixed 80-byte manifest, no maps, all integer fields little endian:
- 0..8 ASCII STRATA01; 8..10 schema u16=1; 10..14 generator u32=1; 14..16 protocol u16=1.
- 16..32 opaque nonzero namespace; 32..64 256-bit seed (all seeds including zero valid).
- 64..72 inclusive absolute coordinate limit in signed i64 cm (1..=10^12); 72..76 nonzero final epoch u32; 76..80 region size u32=400000 cm.
- SHA-256 is implicit in this schema; world ID is SHA-256 of exactly these 80 bytes. Reject other lengths, versions and invalid fields. No external authority or network agreement is implied.
- Coordinate range is +/-10^12 cm (10 million km), with i128 widened arithmetic, overflow rejected, signed Euclidean division and floor rounding. This is a technical bound, not a promise of generated land area.
- Key = world ID || stage u32 || x i64 || z i64 || semantic slot u64. Stage 0 invalid; nonzero stage registry and semantic slot allocation pending A00 agreement. Semantic slots must not depend on mesh order or exploration order. Sample = first 8 bytes of SHA-256("STRATA/sample/v1" + NUL || key || counter u64), interpreted LE. Object ID = full SHA-256("STRATA/object/v1" + NUL || key). Independent domains; no mutable PRNG state; not a secret RNG or unbiased bounded sampler.
- No floats in canonical API. Namespace, epoch and coordinate limit affect world identity. More generator parameters and typed hierarchical IDs need schema review before production.

## Reproduce
From repository root, enter experiments/agent-01. Rust 1.85.1 (pinned locally), Python 3 and Node.js required.

    cd experiments/agent-01
    python3 scripts/oracle.py > /tmp/strata-a01-oracle.txt
    cmp fixtures/vectors.txt /tmp/strata-a01-oracle.txt
    cargo generate-lockfile
    cargo test --locked
    cargo run --locked --quiet --bin vectors > /tmp/strata-a01-native.txt
    cmp fixtures/vectors.txt /tmp/strata-a01-native.txt
    cargo build --locked --release --target wasm32-unknown-unknown --manifest-path wasm/Cargo.toml
    node scripts/wasm-parity.mjs target/wasm32-unknown-unknown/release/strata_a01_wasm.wasm /tmp/strata-a01-native.txt fixtures/vectors.txt
    cargo fmt --all -- --check
    cargo clippy --locked --all-targets -- -D warnings

The Node script actually instantiates the WASM and invokes its exports, reads bounded bytes and compares both native and golden files. No fake JS generator in the parity path. Pointer/length ABI is a bounded fixture-only candidate, not an arbitrary-input mesh API; read after calling exports; no free needed. For ARM64 run native test/vector commands on actual ARM64 runner and compare fixture. Browser smoke and Rust-driven mesh remain separate tasks.

## Evidence and outstanding
Golden values independently computed with Python hashlib/struct on x86_64. This is reference evidence only; Rust toolchain absent in agent runtime and DNS resolution for static.rust-lang.org failed. No native Rust or WASM compilation/execution, rustfmt or clippy results claimed. Lockfile not generated; must be committed after real Cargo resolution, before acceptance. A11 please run commands, preserve outputs and report ARM64. A00 please approve or revise schema, stage registry, object key contract, coordinate range and genesis migration strategy; A02/A10 review proposed WASM byte boundary. Root workspace integration after contracts accepted; remove experiment once production equivalents pass. No changes to prototype or shared backlog; rollback is simply dropping this experimental directory.

Dependency: RustCrypto sha2 0.10.9, https://crates.io/crates/sha2 (MIT OR Apache-2.0; transitive audit pending real lockfile). Python and Node standard libraries only for scripts. No assets, keys, or network services.
