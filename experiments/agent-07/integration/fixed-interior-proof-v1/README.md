# AIP1 fixed-state interior movement proof

This isolated diagnostic verifies a single known tower on one original C1 tile. It is deliberately not a browser stage or a replacement for AGC3, and proves no dynamic door motion or basement.

- Base parcel raw SHA-256 `2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14` from the exact AHP1 recipe in the adjacent directory.
- Apartment overlay: original producer `ea45c8a6092ad72ea70c27d3193263c9b782cfb2`, `tools/metro/export_dev_heavy_apartments.py`, invoke with actual #47 ZIP, native TSV and original baseline index `954d2031…`. Strip only generator stdout's final LF. Exact ASCII input length 483175 SHA-256 `be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2`.
- Use the original local DEV A03 carrier `dev-terrain.json` manifest + type-10 `[-10,4]`; never use 004 or a synthetic floor.

```sh
P=experiments/agent-07/integration/fixed-interior-proof-v1
cargo +1.85.1 run --locked --release --manifest-path "$P/Cargo.toml" -- MANIFEST.bin TILE--10-4.bin EXACT-HEAVY.json EXACT-APARTMENTS.json > receipt.json
cargo +1.85.1 build --locked --release --manifest-path "$P/Cargo.toml" --target wasm32-unknown-unknown
node "$P/test-interior.mjs" WASM dev-terrain.json EXACT-HEAVY.json EXACT-APARTMENTS.json receipt.json
```

Wasm packet is ASCII AIP1 plus four u32 little-endian length-prefixed immutable original records: manifest, type-10, base heavy JSON, apartment overlay JSON. The proof internally runs all-open and sole 00A-entry closed worlds plus a separate stair regression. Each run begins on real C1 near the front apron, and uses only ordinary 60 Hz horizontal movement after the initial spawn. One matching physical leaf replaces its counterpart, not added on top. The negative result is meaningful only if the open route completes, the closed starts from identical observed checkpoints, and it rests within capsule-contact consistency of the selected closed leaf for 30 ticks, exactly before passing the 00A entry. Unknown, modified or trailing input is a rejection. A route failure returns an actual position/target and local prism geometry; it does not authorize a new shape or tolerance change.

Fixture source `4a66821ad1ec4197cccae681a27d0e7c607f7071`. Runtime verification pending until pinned native/WASM executed on regenerated actual inputs.
