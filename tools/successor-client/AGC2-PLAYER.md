# Local AGC2 cluster player

This branch builds a bounded first-person development slice from the exact 37-site A00 index. It does not merge or replace the separate two-building AGS1 check. It uses the regular STRATA player entry and the existing A02 WebGL2 renderer, and asks the certified producer to compute each parcel requested by the current window.

- The original #47 archive and native lot receipt TSV are the same inputs documented in [RAW-BRIDGE.md](RAW-BRIDGE.md). Producer checkout: `d8a0a3bf3d5c954d33151a92718e32323773a15d`, clean. Use its `tools/metro/agc2-cluster-index.json` byte-for-byte, SHA `954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da`. No geometry bodies are staged or bundled with the player.
- Terrain carrier: `dev-terrain.json`, SHA `67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c`. Same exact signed-coordinate native type-10 source as [PRISM-PILOT.md](PRISM-PILOT.md).
- Physics target: exact `6436ed5973a204a155e025a4fa91ab15a60833ba`, `experiments/agent-07/integration/cluster-near-v2`. Reproduced exact WASM SHA-256 on both CI runners and independently built is `91fdc0f9eccb15dd1e4a7d9450334560b0112255eb93dc5a4f4197550d39cef4`; do not swap a different binary into the package without independently matching the staged/runtime identity checks.
- Physical closure is four exact native terrain tiles plus the certified whole parcel set selected from 37. The active windows hold 23 west, 22 middle, and four east parcels. Geometry and draw are derived from those same exact raw bodies, no AABB substitution, no legacy stock, no claim of canonical A05 interiors or A06 producer signoff. Far full-world rendering, atlas, notebook, online federation and engineered access remain separate.

```sh
ROOT=tools/successor-client
python3 "$ROOT/stage_agc2_player.py" /path/to/exact-legacy/city /tmp/strata-agc2-dev \
  dev-terrain.json /path/to/clean/producer/tools/metro/agc2-cluster-index.json strata_a07_cluster_near_v2.wasm
python3 "$ROOT/serve_agc2_cluster.py" /tmp/strata-agc2-dev /path/to/clean/producer source47.zip lot-assignments.tsv \
  /path/to/clean/producer/tools/metro/agc2-cluster-index.json --port 8080
```

Open `http://127.0.0.1:8080/?world=dev-successor` only from the same development machine. Plain URLs retain the separately defined legacy regression entry; the explicit AGC2 route never fetches its data. The local Python transport is a verification bridge, not the finished browser-only generation architecture.

From another process on the same machine:

```sh
node "$ROOT/successor-agc2-integration.test.mjs" /tmp/strata-agc2-dev http://127.0.0.1:8080/
xvfb-run -a python3 "$ROOT/successor-agc2-browser-smoke.py" http://127.0.0.1:8080/ agc2-browser-evidence --browser chromium
xvfb-run -a python3 "$ROOT/successor-agc2-browser-smoke.py" http://127.0.0.1:8080/ agc2-firefox-evidence --browser firefox
```

The live-HTTP/Node test passed real A02/A07 WASM, 8,540 → 8,350 genuine exterior triangles, 36 generated parcel bodies across west and middle including overlap reuse, and byte-exact physical pose at window change. This is not GPU readback. The real browser gate repeats source validation; requires actual WebGL2 readback of matching near sets, real visible buildings and keyboard locomotion, and records the exact pose before/after observed paired seal. The GPU retains old resources through unsealed A07 commit; frames are paused only during the synchronous final swap. Browser failure never triggers a fallback to an unrelated scene. The isolated GitHub workflow publishes diagnostic artifacts only, never Pages.
