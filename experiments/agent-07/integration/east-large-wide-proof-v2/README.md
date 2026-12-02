# ELS2 physically verified ordinary-width East two-section proposal

Original exact ELS1 narrow case remains in its [separate proof](../east-large-proof-v1/README.md). This uses unchanged original parent reserve and exact East [5,3] C1 terrain, no floor scale, body, cutoff, or other stage changes. Actual A05 `9efef156577031a8eacc47d08b418d9c144c4685` wide export uses original ZIP + native East TSV + pinned reserve and writes exact canonical no-LF SHA-256 `2e0b36e3a85dabed89ccc2b87db5c4982112acbc9759e9b17c59238d227a029a`. Independently compared raw objects: all closed door poses, original two exterior open states, 1,161 static building prisms, four real joint pieces, external mesh, both approaches, all stairs and A/B routes unchanged; only ten C selected open states and C centers change.

```sh
P=experiments/agent-07/integration/east-large-wide-proof-v2
cargo +1.85.1 run --locked --release --manifest-path "$P/Cargo.toml" -- manifest.bin tile.bin RESERVE.json EXACT-WIDE-TWO-SECTION.json > native.json
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-east-wide.mjs" WASM east-terrain.json RESERVE.json EXACT-WIDE-TWO-SECTION.json native.json
```

Compiled source `d884a5cd1dce4a687a7c0b78d2d5a7f5501b475e`, Rust 1.85.1 native and Node WASM PASS with full parity and rejection controls. Local WASM SHA `0dfc9a409848769a1c443d50532821cf25236569c550813b669728e4fcee3f41`.

- East native approach, exterior, stairs and actual C living: 52 source points, 32.852m, 971 ticks, actual upper Y752.9401m, ordinary 5.9cm driver radius (not earlier 6mm selective targeting).
- At actual east C transverse doorway plane X590.25m, intentional opposite body trajectories passed at **−27.115cm/+26.152cm** from revised authored nominal Z345.28m. Crossing targets were nominal ±25cm; positive approach lead +5.5cm offsets ordinary approach stop radius, with same normal physical gait, no caller pose or narrow artificial tolerance. Same actual room reached, 971/972 ticks, zero recovery.
- West 55 checkpoints and 36.709m to B kitchen, exact old joint wall stops X581.2499; both independent original front-only closed states stop at old 0.3001m actual contact. No modeled body jumps, no shape resizing.

Not browser input/GPU acceptance, ordinary keyboard usability or actual historical occupancy. Wider selected *held-open* fixed pose does not authorize dynamic intermediate swing. This proof changes no old west or AGW1 branch.
