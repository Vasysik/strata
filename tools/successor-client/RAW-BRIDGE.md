# On-demand raw successor bridge (development only)

This is the existing local successor entry, now able to ask the actual #47 producer for two known parcels at runtime. It is not a new game or standalone map. An explicit `?world=dev-successor` request checks the raw geometry and intentionally disables Play. No A02 draw or A07 movement occurs, no legacy scene is requested, and no placeholder box or old catalogue is substituted.

The local HTTP server computes each registered parcel using the actual pinned Python source, not a prepacked mesh file. The native source archive and lot-assignment TSV are SHA-256 checked, the producer checkout must be clean at the exact revision, and intake validates the causal assignments and terrain. Browser code independently checks the exact response hash, parcel/decision/terrain identity, bounded indexed mesh ABI, strictly convex raw solids, and absence of A05/A07 admission. These are hash commitments, not signatures. Unknown parcels and altered responses are rejected. The Python server is a temporary development bridge; do not ship it as runtime architecture or expose it beyond loopback.

## Test with the exact source

Inputs:
- Original #47 artifact 15641783493 from run 46948328207: SHA-256 `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`.
- Actual native lot assignment TSV: SHA-256 `941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63`. This is the complete TSV verified by `tools/metro/audit_lot_assignments.py`, not a fixture or a few manually copied rows.
- A clean checkout of Vasysik/strata producer branch at `254c0f0c2b244caf951609de2bae41d64c1a32bb`.
- Exact old CI package, used only to stage existing engine/app assets, as specified by [DEV-ENTRY.md](./DEV-ENTRY.md).

First produce `raw-pins.json`. This commits hashes for the tested parcel payloads; the pins file retains no geometry arrays, and the server repeats generation on every request.

```sh
ROOT=tools/successor-client
GEN=(python3 "$ROOT/serve_raw_successor.py" --producer-checkout /path/to/clean/producer --archive /path/to/15641783493.zip --assignments /path/to/lot-assignments.tsv)
"${GEN[@]}" make-pins -1 0 1 \
  --parcel c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9 \
  --parcel 2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb > raw-pins.json
python3 "$ROOT/stage_successor_entry.py" /path/to/old/city /tmp/strata-raw-dev --raw-pins raw-pins.json
"${GEN[@]}" serve /tmp/strata-raw-dev raw-pins.json --port 8080
```

Open `http://127.0.0.1:8080/?world=dev-successor`. Expected: two terrain-bound rotated parcels (housing and workshop), 514 triangles/177 raw collision solids, then blocker `SUCCESSOR_ROTATED_COLLISION_UNADMITTED`. For an automated entry/transport verification from another process:

```sh
node tools/successor-client/raw-development-producer.test.mjs /tmp/strata-raw-dev http://127.0.0.1:8080/
```

This test executes real endpoint requests over TCP and the real staged entry's JavaScript using a DOM shim. It is not a successful Playwright/browser-game pass.

## Remaining admission gap

The raw source carries exact x,z,y centimetre vertices, material indices and convex x/z corner numerators with denominator 1,000,000. It does not carry an A05 DEV BuildingPlan, independent A02 mesh receipt, A07 rotated-collision packet, or A06 binding. Never convert a rotated solid into an axis-aligned box or use the visible geometry as an admitted physical scene. Positive entry still requires engine-ready terrain, engineered access, exact oriented A05/A07 contracts (with independent GPU/physics audit), and A06 material bytes. The browser-only production direction is a deterministic Rust/WASM port driven by separately verified source-only lot/terrain inputs, not the development server.
