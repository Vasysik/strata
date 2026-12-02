# HCL1 live DEV hillside physics

Separate local, fixed-context A07 stage. It loads the exact proven HCP1 original-source assembly, not AGC4, 004, an excavation editor, a generic package, or a new controller. World coordinates use metres in X/Y/Z. Initial source-road anchor is (-875, 768.395, 512.5); bounded authored movement stays within host `[-9,5]` inset 0.35 m in X/Z. The three original adjacent tiles are unchanged backing geometry, not independently traversable regions. No AGC4 or HCP1 file was changed.

## Exact input

ASCII `HCL1`, LE u32 positive monotonically increasing revision, then exactly eight LE u32-length-prefixed byte blobs in order:

1. Original 160-byte C1 carrier manifest.
2. Original 1057-byte C1 type-10 west `[-10,5]`.
3. Original type-10 north `[-9,4]`.
4. Original type-10 host `[-9,5]` (verified only; no original host columns are emitted).
5. Original type-10 east `[-8,5]`.
6. Raw cut JSON SHA-256 `c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9`.
7. Raw basement JSON SHA-256 `0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b`.
8. Raw upper JSON SHA-256 `fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305`.

See adjacent [HCP1 proof](../hillside-cut-proof-v1/README.md) for actual origin, exact matching carrier, payload generation, and negative physical experiment. No overlay/fallback original host geometry, no extra bytes. Hard packet cap 256 KiB. Typed source check includes exact original C1 byte/world/epoch and terrain seams, exact shared cut faces/footprint/grades, bounded layout and positive-volume collision rejection.

## Runtime entry points and synchronization

`a07_hillside_live_reserve(size)` returns a nonzero address in WASM linear memory for valid size; copy full packet there. `prepare()` consumes the staged byte buffer. `validate(revision)`, `commit(revision)`, `abort(revision)`, `rollback(revision)`, `seal(revision)`, and `advance(elapsed_ns: u64, x: f64, z: f64, flags: u32)` return zero on success. Flags 1 sprint, 2 crouch, 4 jump, 8 unfocused. Candidate can be discarded with abort before commit; after commit, rollback or seal same revision before any advance. A used successfully prepared revision can never be reused after rollback or abort.

The host must build graphics from the **same pinned mesh and architecture** and prepare checked graphics and A07 before publishing. Pause motion/drawing around the paired commit, retain previous graphics or empty scene for rollback, compare both candidate identities, commit both while still provisional, seal the corresponding revision and only then resume or expose the scene. If graphics commit fails, roll A07 back and restore/discard graphics. The original host C1 top must be replaced in GPU as well as collision. Render the actual 28 exposed vertical cut sides from the packet; A07 models them via the boundary of retained columns, not as duplicate blockers. GPU proof and visible browser gameplay remain downstream.

`read(field)` sees old sealed state until seal, never provisional. Fields 0..2 XYZ, 3 grounded, 4 sealed revision, 5 tick, 6 recoveries, 7 blocked advance, 8 active, 9 host CX, 10 total architecture prisms, 11 host CZ, 12 exact replacement applied, 13 retained top faces, 14 exposed wall faces, 15 bed faces, 16 original host columns (0), 17 actual support material (1 source terrain, 2 engineered/structure). No active: 8 and 12 are 0, other values NaN. Same evaluated controller/support, speed and geometry rules as previous proof; no hidden spawn after commit.

## Verified live replay

Compiled source `2789f8c18717a4ff9fb607039f7b458fd62ffb5e`, Rust 1.85.1. Local independent WASM SHA-256 `e3addf61d54c91a5ac21dae76ac14e085c2f70219b22cac73d4d966aeb2ef57a`. Canonically remapped build SHA-256 `ed5deaa05b2e98b1f1ec97836a7096b62db6ddfd47d1ae72a9ee302a9db69662`; both pass independently.

```sh
P=experiments/agent-07/integration/hillside-live-v1
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-live.mjs" WASM dev-terrain.json CUT.json LOWER.json UPPER.json NATIVE-HCP1-RECEIPT.json
```

Real source route via public A07 WASM controls: 103 exact feet/tick/support witnesses match the independent HCP1 native route, 162.4676667 m, 4,953 ticks, cellar Y765.4001 m, zero recovery. Unsealed initial candidate cannot move or show state; rollback restores no scene. On the real cellar floor a same-source rev4 commits invisibly, forbids movement, rolls fully back and rejects stale rev4. Rev5 then seals with unchanged pose/ticks/support and the same controller walks out to the original street. Nine malformed inputs reject (including wrong ordering and source, absent end record and trailing bytes), with additional stale/abort/wrong-seal negatives. Observed no original target colliders. This is actual live ABI parity, not renderer or browser acceptance.
