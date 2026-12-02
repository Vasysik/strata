# Shared local prism pilot

The isolated A10 stage wires the regular `s1-app → openS1 → openCity` path to the exact local successor pilot. Both its renderer and controller use the original eight A03 C1 type-10 tiles and the same two immutable, terrain-bound diagonal housing/workshop responses. Those two buildings are an integration test window, not a limit or target for the final city.

- Rendering is the original A02 WebGL2 backend. Its successor-only projection invokes the actual A02 Rust/WASM terrain path; raw exterior render ranges are separately labeled `DEV-PRISM-v1`, not A05 records. No geometry from 004 or from the old 63-building preview is shown. Local deterministic material pages use the A06-compatible RGBA/R8 format and are separately keyed to the terrain/body hashes; this is not an A06 producer sign-off.
- Physics is the pinned A07 successor WASM (`25097bc10ce35f61a7e9f5ee6c9e39a33de58023bb09c6d0837982df9696814f`) for a true controller over the exact C1 slopes and rational rotated prisms. The adapter sends the original compact per-parcel response bytes in AGS1; no browser reserialization or box fallback. The renderer starts paused, checks GPU buffer and material readback, and only then commits/seals A07 and enables Play. Rejected setup does not expose a provisional scene.
- Development-only: finite source window, only the two exterior buildings, no admitted A05 interiors or engineered access, no route streaming, notebook or online federation. The natural alignment is not promoted to an engineered road. This stage is never sent to Pages.

## Reproduce locally or in a real browser runner

Follow [RAW-BRIDGE.md](RAW-BRIDGE.md) for precise source ZIP, actual native assignment TSV, clean producer checkout and `raw-pins.json`. Use the exact stable A07 build above; the terrain JSON SHA-256 is `67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c` including its final newline. It can be generated with producer `99419c3a`:

```sh
python3 tools/metro/export_dev_terrain_c1.py source47.zip -11 4 -8 5 > dev-terrain.json
```

From the client checkout, replacing local paths appropriately:

```sh
ROOT=tools/successor-client
python3 "$ROOT/stage_successor_entry.py" /path/to/exact-legacy/city /tmp/strata-prism-dev \
  --raw-pins raw-pins.json --prism-terrain dev-terrain.json \
  --prism-wasm strata_a07_successor_admission.wasm \
  --prism-wasm-sha 25097bc10ce35f61a7e9f5ee6c9e39a33de58023bb09c6d0837982df9696814f
python3 "$ROOT/serve_raw_successor.py" --producer-checkout /path/to/clean/producer \
  --archive source47.zip --assignments lot-assignments.tsv serve /tmp/strata-prism-dev raw-pins.json --port 8080
```

There is no public launch URL. On the machine running this test, open `http://127.0.0.1:8080/?world=dev-successor`. The real browser gate runs from another process on that same machine:

```sh
python3 -m pip install playwright==1.55.0
python3 -m playwright install --with-deps chromium firefox
xvfb-run -a python3 "$ROOT/successor-prism-browser-smoke.py" http://127.0.0.1:8080/ evidence-chromium --browser chromium
xvfb-run -a python3 "$ROOT/successor-prism-browser-smoke.py" http://127.0.0.1:8080/ evidence-firefox --browser firefox
```

The smoke asserts genuine WebGL2 readback of all eight C1 ranges and both meshes/atlases before Play, then presses the real Play button and moves with noninjected keyboard input, records frames and pose, rejects recovery and legacy-world requests. It is not a long route/visual acceptance test. The branch-only GitHub workflow `adot-successor-prism-browser.yml` contains the exact native TSV reproduction steps and does not deploy. The A07 pin here is reproduced byte-for-byte on the two GitHub runner jobs and an independent local build when checkouts, Cargo home, target, toolchain, and remap flags all match.

## Independently checked in Node

The real A02 WASM projected eight C1 ranges and 514 raw exterior triangles; changing one source byte failed closed. Both material payload hashes differed by source. The independently checked local A07 WASM from the same locked source accepted the shared packet (90,880 bytes), ignored pre-seal movement, then moved a grounded controller about 3.50 m in 60 ticks with zero recoveries; tamper did not mutate the last committed pose. These results establish projection/packet parity only, not a positive browser GPU audit or visible first-person route.
