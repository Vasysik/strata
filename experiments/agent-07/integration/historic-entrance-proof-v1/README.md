# HEN1 source-bound historic 08da street-to-upper-threshold proof

Single local successor-only diagnostic. No live A07 stage, new general floor codec, 004, AGC4/AGD5/HCL1 edits, browser approval or dynamic historical exterior interaction.

Actual producer `2f55fdbeeaf18b800a245e1b96cea16a5e21d3ca:tools/metro/export_dev_historic_houses.py` with verified #47 artifact, west native assignments and original 954d2031… cohort index. Take canonical no-LF `houses[0]`, raw SHA-256 `319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32` (141,320 bytes). Use original AGC3 ensemble base parcel `08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3` from actual exporter, SHA-256 `0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb`. Use exact terrain carrier C1 manifest and original type-10 west `[-11,5]` and host `[-10,5]`; independent original 11-sample shared seam. No added terrain, material fallback or flattening.

Only 2 exact source inner *closed core decks* are removed, records hash `f4c895677855817e76b22c6a409f9136de3a5a8dd6818ed8456144c9f00336c5` and `d09148118928d5b6ca08fb30a7bff2f79f5741725fa52553fa6fc4f177ebc91a`; original exterior/pier geometry remains. Full local roster 125 retained +112 new structural/fixture components +16 independently selected source-authored leaves; exact rational shape overlap checked. Sole weathered outward external leaf is `b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675`; negative selects its exact closed part while all others remain unchanged. Fixed states only.

```sh
P=experiments/agent-07/integration/historic-entrance-proof-v1
cargo +1.85.1 run --locked --release --manifest-path "$P/Cargo.toml" -- manifest.bin tile--11-5.bin tile--10-5.bin BASE.json HOUSE.json > native.json
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-historic.mjs" WASM dev-terrain.json BASE.json HOUSE.json native.json
```

The WASM request is ASCII HEN1 plus five LE u32-length-prefixed original blobs in CLI order. Only exact inputs. Five independent byte corruption probes and trailing packet rejection. The native route follows `street_route` + `stair_paths[0]` + `apartment_routes[1]["01-kitchen"]`, dropping only duplicate connecting endpoints.

## Verified source proof

Compiled source `fd481aa34bbf6f6bfe9ba809dc24fc33bac59f5a`. Pinned Rust 1.85.1 native + Node WASM PASS with full receipt parity to 1e-8. Local WASM SHA-256 `b3aa924cb2b19849797dfa827717d9db0372c8be08096d2c72daea92497ed181`.

- Open: one start on original street, 51 original checkpoints in sequence (source grade, protected stoop, outward leaf, common foyer, real supported switchback and upper common landing, actual apartment kitchen threshold), 36.8213897 m in 1,088 ticks, zero recovery/teleport; floor rises from 767.85 m at foyer to 770.65 m (+2.80m); actual max fixed step up/down 0.18 m. Final feet (-983.979343450, 770.6501, 510.870861684) m.
- Sole original front leaf closed: exact observed prefix; at doorway checkpoint 22, body stops grounded at (-990.9485, 767.8501, 512.490000028) m and stays stalled for 30 ticks, 0.3001 m from actual closed physical leaf. Stops before foyer; no changed source waypoints or recovery.

No claim for other houses, movement beyond tested room threshold, dynamic hinge or a playable browser scene.
