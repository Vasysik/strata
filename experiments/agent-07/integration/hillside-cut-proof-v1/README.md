# HCP1 exact hillside replacement and crossing diagnostic

A versioned, feature-gated DEV diagnostic. Legacy physics and AGC4 remain separate. No building actuators, general excavator, renderer or public world approval.

Regenerate these exact JSON inputs with actual artifact 15641783493, pinned lot assignments, and unchanged workspace `dev-terrain.json` (SHA-256 `67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c`). Strip only the producer's one final LF:

- `f45bf3ac`, `tools/metro/export_dev_hillside_excavation.py`: raw `c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9`, 19,665 bytes.
- `91d463c9`, `tools/metro/export_dev_hillside_podval.py`: raw `0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b`, 27,031 bytes.
- `609d7fe9`, `tools/metro/export_dev_hillside_living_floor.py`: raw `fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305`, 56,350 bytes.

Each exporter takes the three exact inputs in that order. Decode original manifest and four original type-10 records from carrier base64, with no rewriting.

```sh
P=experiments/agent-07/integration/hillside-cut-proof-v1
cargo +1.85.1 run --locked --release --manifest-path "$P/Cargo.toml" -- MANIFEST.bin TILE--10-5.bin TILE--9-4.bin TILE--9-5.bin TILE--8-5.bin CUT.json LOWER.json UPPER.json > native.json
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-hillside.mjs" WASM dev-terrain.json CUT.json LOWER.json UPPER.json native.json
```

The packet is ASCII HCP1 + LE u32 seal code 1 + the same eight original length-prefixed inputs. Everything must validate before the proof constructs one local world; it exposes no mutable active session. No synthetic floor, uncut fallback, force movement, altered controller or post-spawn reset. The host C1 record is validated and landmarks are recomputed from it. The original target's 200 columns are absent from the edited world; its three true existing cardinal neighbors stay unchanged. The target collision uses the original shared producer mesh's 230 retained upward and 14 engineered bed faces. Its 28 vertical wall faces are exact visible sides of those retained terrain volumes, not 28 additional duplicate blocking solids. Independent topology checks all 40 original signed outer edges/30 actual neighbor segments plus canonical carriage and projected partition. The east/west replacement is bounded inside one tile and does not authorize changing its neighbors or the unloaded south.

The motion criterion is one actual controller walk from the source road onto the foyer, through each source route to the six upper rooms and back, down the everyday basement steps to the actual room, then back up to the source road. A separate original uncut comparison may not pass into the intended cellar. Rejections cover unsealed state, wrong original carrier, wrong cut/lower/upper bytes, duplicates and trailing data. Source `abd0349d4f4ac8766d2489539ee20393f655a099`; runtime result pending.
