# ACP1 independent civic physical proof

The A00 candidate is deliberately separate from AGC2. This diagnostic stages only the exact natural carrier tile `[-9,4]` and the 52-site-specific rational oriented raw prisms from City `f9e60fcb74ac68cdfdabf87003b565a76c05c698` (not an A05 admission or a playable browser). It does not replace any pin, collider, engine code or ABI on AGC2/AGS1/004.

## Exact inputs

- Original A03-derived C1 carrier manifest and `[-9,4]` type-10 record from the verified `dev-terrain.json`. Decode base64 without modifying bytes.
- Civic raw file: `canonical(build_civic(actual_zip_bytes,native_tsv_bytes))`, no newline. Plain SHA-256 `4c41938688561ff2e901ccc488a0c14a3f97d4242ccf2a74e937d1be0a706f4e`; A00 decision-domain content `54f525de4898f770323e98795b75b32b5896bcd1b6aaecbfc36edf24c820c393`.
- Actual #47 ZIP 15641783493 SHA-256 `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`; independently verified native TSV SHA-256 `941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63`.

```sh
cargo +1.85.1 run --locked --release --manifest-path experiments/agent-07/integration/civic-route-proof-v1/Cargo.toml -- manifest.bin tile--9-4.bin civic.json > native.json
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path experiments/agent-07/integration/civic-route-proof-v1/Cargo.toml
node experiments/agent-07/integration/civic-route-proof-v1/test-civic.mjs WASM dev-terrain.json civic.json native.json
```

The packet is ASCII ACP1 followed by three little-endian u32 length-prefixed original byte records: manifest, terrain tile, civic JSON. Native/WASM independently validate the same pinned bytes and exact oriented geometry.

The controller spawns only once on real source ground 65 cm before the frontage edge, checks material 1 and bounded spawn, then receives horizontal movement only with no jump, crouch, teleport or recovery. It visits all 19 source waypoints in order, including lower and upper hall with tight height checks, records actual motion envelopes and fails closed at the first blocker. Reports provide reason, exact player pose, target, tick, contact material and local prism roles/bounds rather than modifying physics. Render and full browser acceptance remain separate.

## Verified result

Locked Rust 1.85.1 native and wasm32 builds ran on exact source `230b869b7480bd4c2cf0a8c5e1175f7cde87f47e`. Exact native and Node WASM agree on all 19 physical waypoint observations (role, tick, material and coordinates within 1e-8 m). The controller covered 29.164333 m in 862 fixed ticks, from natural feet altitude 764.2097 m to 765.9001 m at the upper hall, with maximum per-tick horizontal travel 0.0338333 m, maximum vertical change 0.15 m, and zero recoveries. Modified original civic and terrain bytes were both rejected. Verified local WASM SHA-256 `aee69211fb5f7837e2809fafe4c02e5814a0655712851168bdfae5c26add2f5c`; this is the measured local binary, not a path-remapped cross-machine golden.

The proof covers this single civic site, not a public release, full 37-site physics/renderer pairing or lifted interiors generally. AGC2 and 004 are unchanged.
