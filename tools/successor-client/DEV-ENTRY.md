# Local successor entry

The staging command copies an exact, manifest-verified A10 runtime into a new local development directory. It changes only the regular game's entry and source dispatch, not the legacy package or production workflows. It does not create terrain, building geometry, or a new generator.

```sh
python3 tools/successor-client/stage_successor_entry.py /path/to/legacy/city /tmp/strata-successor-entry
node tools/successor-client/successor-entry.test.mjs /tmp/strata-successor-entry successor
node tools/successor-client/successor-entry.test.mjs /tmp/strata-successor-entry legacy
python3 -m http.server 8080 --bind 127.0.0.1 --directory /tmp/strata-successor-entry
```

Open `http://127.0.0.1:8080/?world=dev-successor`. Before the successor producer exists, Play is disabled with `SUCCESSOR_PRODUCER_MISSING`. Explicit successor never falls back to the legacy scene, history, terrain, material, map or audio assets. Plain URLs retain the separate legacy test path. Public hosts cannot activate successor mode, and staged `build.json` explicitly forbids publication. No workflow uses this stage.

## Required producer inputs

Once the independently verified build inputs exist, stage with both `--pins /path/to/independent-pins.json` and `--input-dir /path/to/successor-input`. Pin file schema is `strata-a10-successor-entry-pins-v1`; SHA-256 fields are `sceneSha256`, `architectureSha256`, `terrainSha256`, `materialsSha256`, and `sourceModuleSha256`. These bind five files in the input directory: `scene.json`, `architecture-receipt.json`, `terrain-receipt.json`, `materials-receipt.json`, and a bundled self-contained ESM `source.mjs`. The stage verifies all five before copying. The player verifies them again, and imports the verified source bytes without fetching a second copy.

- The separate scene must declare `stage: "dev-city-successor"`, `canonicalWorld: false`, `E1: false`, `closedDevelopmentPresence: false`, `horizon: true`, exact `contextId`, `sourceWorld`, `natureContextId`, `planningContextId`, `citySha256`, and `grammarSha256`. Old 004/63-building identities are rejected. Also supply SHA-256 pins in `physics.admissionSha256` and `physics.controllerSha256` for `strata_a07_dev_admission.wasm` and `strata_a07_controller.wasm` in the input directory.
- The three receipts have schemas `strata-a10-successor-architecture-v1`, `strata-a10-successor-terrain-v1`, and `strata-a10-successor-materials-v1`. Each must match all six identity fields on the scene, attest `actual: true`, and pin its actual producer payload in `payloadSha256`. These are A10 intake manifests, not invented producer receipts: the verified source module must validate the bound A05/A03/A06 payloads. Omitting them gives a typed blocker; passing their checksum alone does not accept a playable scene.
- The source module exports `openVerifiedSuccessorSource({scene, receipts, base, physics})`. It opens the validated producer sources from `base`, verifies actual payload and codec lineage against the receipts, and returns `{codec, expectedPlanHash, resolveGeneratedParcel, openPlayerSource, close?}` using the contract in [README.md](./README.md). `openPlayerSource({architecture})` returns the plain A10 city-source object, with `catalog.spawn`, `origin`, exact context/grammar fields, `build`, `verifyAudit`, `windowKey`, `roomAt`, `stats`, `createExploration(bound)`, and `horizonProvider`. It may provide `showMap(feet, notes)`, returning true only after installing its own world map. It cannot depend on the old 63-building catalogue or history.
- A10 wraps the shared source's `build` and horizon methods. The first physics window must contain actual terrain and at least one plan admitted via `architecture.load(parcel, 'complete')`. Physics colliders and near-render meshes must match the admitted bytes and plan hashes; later natural-only windows are allowed. The horizon provider accepts `load(candidate, signal, {loadExterior})` and can only render A05 meshes obtained from that specific call's exterior-only provider. Any failed proof blocks the scene. The existing GPU audit and A07 transactional admission still execute separately.

No accepted `source.mjs` bundle currently exists for #47. Its planning lots and A03 map WASM are insufficient for a playable world. Real oriented A05 plans, terrain/approaches admitted by the actual collision contract, and source-bound A06 material payloads must be supplied before a positive browser run.

## Evidence scope

The entry tests use the exact legacy runtime modules and a small DOM shim to show dispatch and fail-closed boot. The legacy test stops at the actual city-intake fetch, before renderer creation. The separate generated-architecture test executes actual A01 WASM with actual A05 bytes from the frozen package. Neither test claims that the staged code passed a browser gameplay route, or that the successor generated anything.
