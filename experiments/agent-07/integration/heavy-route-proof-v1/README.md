# AHP1 independent eight-storey access proof

Isolated native/WASM diagnostic for actual producer `d5f44b0486e136354f0ce4ed252230888651b18d`, lot `6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f`. It loads exactly 303 oriented raw prisms and the original source carrier tile `[-10,4]`. No existing AGC2/civic/AGS1/004 or rendering files are changed.

## Exact inputs

- Original A03-derived C1 carrier manifest and `[-10,4]` type-10 tile bytes from verified `dev-terrain.json`. Decode base64 without modifying bytes.
- Generate parcel with `python3 tools/metro/export_dev_heavy_ensemble.py ZIP TSV --source-index INDEX --parcel 6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f`; strip only stdout's final newline. The exact raw ASCII file is 306,704 bytes, SHA-256 `2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14`. Raw decision id recomputes to `fca8cd9f87d300d361a97da2d422e81f36077cc35a6eebf414c1537a5ac7c54e`.
- Actual #47 ZIP 15641783493 SHA-256 `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`; verified native TSV `941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63`; original cohort index `954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da`.

```sh
cargo +1.85.1 run --locked --release --manifest-path experiments/agent-07/integration/heavy-route-proof-v1/Cargo.toml -- manifest.bin tile--10-4.bin heavy.json > native.json
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path experiments/agent-07/integration/heavy-route-proof-v1/Cargo.toml
node experiments/agent-07/integration/heavy-route-proof-v1/test-heavy.mjs WASM dev-terrain.json heavy.json native.json
```

The packet is ASCII AHP1 followed by three little-endian u32 length-prefixed original byte records: manifest, terrain tile and parcel JSON. Both runners use the same validated actual solids and unchanged A07 controller. A result can be FAIL even when bytes and geometry were admitted: it gives the first unreachable or unsupported source waypoint, exact observed pose/tick and nearby prism roles and Y bounds. The source path has 158 ordered waypoints, including eight frontage treads, a front door, ground landing and seven 19-step alternating flights with exit/turn landings. Just one bounded spawn held on original material-1 street ground; every later motion is standard 60 Hz walk input, no teleport, jump, crouch or recovery. Actual landing heights are required within 4.5 cm, and reporting does not substitute geometry approval for passage. No whole-sector or browser claim.

## Verified actual-source result

Locked Rust 1.85.1 native and wasm32 builds ran with proof implementation `3c2a8d25e01dcbdfb6b59576dd0b5e2c5e512ebf`. The real controller covered 90.319845 m over 2,671 fixed ticks with all 158 source checkpoints reached, from real street altitude 765.2153 m to final upper landing 785.9701 m (gain 20.7548 m), with zero recoveries, jumping or teleporting. Maximum single-tick displacement was 0.0338333 m horizontal and 0.15 m vertical. Native and Node WASM matched all observed checkpoints; both tampered original asset tests were rejected. Local measured WASM SHA-256 `7daaac627a6cb57dfce37cabc88bec17c4005c48d37bda64e8f81eb92fa8c476`. This is a true physical route result for one lot, not whole-ensemble, renderer/browser, canonical A05, or public acceptance.
