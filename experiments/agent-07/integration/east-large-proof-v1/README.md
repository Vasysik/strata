# ELS1 exact planned-east two-section physics witness

Separate source-based A07 diagnostic on the authentic original dry terrain. Verifies a planned 34.5 × 13 m paired five-storey mass with independent routes. No applied construction, actual occupancy, historical certification, dynamic door, browser acceptance or existing west-stage edits.

## Reproduce

Actual source `96a59452c6d514488ecaebdca3d7ff7b0efd5547`:
```sh
python3 tools/metro/export_dev_large_sectional_candidate.py actual47.zip lot-assignments-east-0_0.tsv --parent-reserve tools/metro/east-99c-planned-housing-reserve.json
python3 tools/metro/export_dev_terrain_c1.py actual47.zip 5 3 5 3
```
Strip only generator final LF; exact 1,429,068-byte result SHA-256 `5bf20b20727f7c1dbbd63120b43ce93633d886c5afdcd0a3d1a13d2510aff0b7`; reserve original raw `d6d6d75896fdf016ba3468e3c12428f25fe709ddfaf66b8225da13efe78f0e83`. East original [5,3] C1 raw record `1c03da2486e25d12a3b7733ab18381f4d932e18cf5affbf59c960de6ee76c717`; record ID `3cd3653396ac11806544b5f22121f9c82075b3fceeb74b3a4e98a9c422e763c6`; exact 160-byte local DEV carrier manifest `f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1`. Decode manifest and original 1,057-byte type-10 base64 without rewriting.

```sh
P=experiments/agent-07/integration/east-large-proof-v1
cargo +1.85.1 run --locked --release --manifest-path "$P/Cargo.toml" -- manifest.bin tile.bin RESERVE.json TWO-SECTION.json > native.json
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-east-section.mjs" WASM east-terrain.json RESERVE.json TWO-SECTION.json native.json
```

Native+WASM Node PASS, physical source `36dc7e6ad2348e646419680ae25f0a627d1353a9`, independent local WASM SHA-256 `e3c1b7ad5a672d23654e8bb1b1d2e01dcc9e847e3e044bfba3a17bb1b368da61`. Exact original object and canonical lineage verified; uncut old A03 C1 with complete 1,307 source prisms including 4 nonbearing expansion-joint closures and exactly one state from each of 142 physical exterior/interior leaves. Four original-byte tamper controls and trailing data reject. Native/WASM receipts agree to 1e-8.

## Observed fixed-scale body routes

| Real source entry | Actual open route | Contact of only that entry closed |
|---|---|---|
| West external street X573.25m | Source verge, literal stoop/exterior, switchback to B kitchen; 55 goals, 36.709m, tick1,085 | Closed physical front leaf and real grounded stop at Z335.7799m, tick229, 30 stationary ticks, 0.3001m exact skin-clear contact |
| East external street X590.75m | Independent source verge, literal own stoop/exterior, switchback to C living; 52 goals, 32.881m, tick974 | Same physical contact distance/time at independently positioned original leaf X590.75m |

Both endpoints at actual Y752.9401m (+2.70m from common 750.24m sill), no recovery, forced displacement or teleport. Actual max fixed vertical movement 0.17m. Same exact paths before each first actual contact; one west last stoop sample differs 2.93mm where the closing physical leaf begins to constrain movement, with identical tick and exact earlier 23 samples. Direct continued +X movement upstairs from actual West B kitchen reached X581.2499m and stopped grounded for 30 ticks at the actual bearing-end-panel X581.55, before joint [581.75,582.25]m. It does not cross by hidden connection or blank collision.

**Do not use the East C interior pass as ordinary-input launch acceptance.** The authored open leaf ends at Z345.37m and existing partition begins at Z346.00m; 63cm horizontal gap for actual 60cm solver body. General 5.9cm route stop tolerance fails at Z345.6604. The positive probe decelerates within 6mm of unchanged authored center Z345.68 before turning, still ordinary 60Hz walk input with unchanged physics. This proves physical feasibility, while a source-authored wider doorway relation or different compatible swing/jamb placement remains desirable to make normal player input robust. No shape, source dimensions, recovery threshold or player width changed to pass.
