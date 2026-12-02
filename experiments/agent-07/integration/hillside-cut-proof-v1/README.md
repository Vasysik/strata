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

The motion criterion is one actual controller walk from the source road onto the foyer, through each source route to the six upper rooms and back, down the everyday basement steps to the actual room, then back up to the source road. A separate original uncut comparison may not pass into the intended cellar. Rejections cover unsealed state, wrong original carrier, wrong cut/lower/upper bytes, duplicates and trailing data. Runtime source `ff96ee32afcd31912ef58df03ef78f2fa2e026a8`.

## Verified exact original-source result

Rust 1.85.1 locked native and Node WASM both PASS, independently repeated. One spawn produced 103 verified checkpoints over 4,953 unchanged fixed ticks and 162.4676667 m actual path. From street feet Y 768.3072 m, the player used the existing front stoop, visited the six authored rooms across both upper-floor dwellings, descended to cellar Y 765.4001 m, immediately ascended the same stairs and returned to the street (Y 768.3042236 m). Zero recoveries; max horizontal/vertical step 0.0338334/0.1700 m. Natural short gravity intervals were observed on the descending steps; the longest was ten fixed ticks. No jump or teleport used.

The original-control world has exactly the same 33+61 building prisms and the same observed route through the six rooms. With the original uncut C1 target present instead of the replacement, it fails basement descent at witness 66 (tick 4,137) on original material 1, standing Y 767.0602058 m versus authored step 766.70 m. The edited world reached all later basement and exit witnesses on its actual structure. The edited target has no original host columns; unchanged neighboring C1 columns 600, signed boundary 40, actual neighbor seam segments 30. The eight input negative controls reject, and native/WASM complete receipts agree to 1e-8 at each numeric sample.

Separate independent WASM builds, different local paths: root exact checkout SHA-256 `ba8a022eebb6cba51196249d796d53825ba32ad6938f2a65a1c62b650b8409f6`; independent QA SHA-256 `5296377c4172ccaaac618f209793b083321fcf2f0fa1bdad62f08de1c13e4f9d`. These are not a single independently reproducible browser package. No renderer transaction, legacy edit, AGC4 delta, general-purpose excavation system, or browser route is claimed.
