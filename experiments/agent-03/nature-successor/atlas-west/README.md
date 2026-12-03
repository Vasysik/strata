# AW2: geographically bound map of the local AGP1 West district

This derivative is deliberately separate from AGW2, the original AGP1, the combined visual+pond candidate and 004. It does not publish an application or change movement, collision, saves, geometry, material, generated content, or public E1. The original host's **one** `showMap` callback becomes an optional, same-origin read-only map panel. Publishers must not apply the hook indiscriminately to another build.

## Source linkage and scope

- [A03 geographic source](../REGION-GROUND.md), actual x86 WASM SHA-256 `80174742bf496cb80bb8f68145cf5d065a20ca96835281ef83cb5d2eb1895fa5`, natural context `79dca8…`. Native map region `[-1,0]` hashes `8db13e47…` and `08c8f857…`.
- C1 development source namespace `c63284…` and planning/AGP1 scene namespace `93a79f…` are **not** the A03 natural context. Binding is not based on comparing these different IDs. Original 15044-byte dry carrier `67abcc14…` and original 22128-byte pond `e35bbad8…` share exact source archive `1b3d72ae…`, actual A03 terrain hash and explicit signed absolute XYZ centimetres. The code checks the full hashes, raw C1 coordinate header, 10m sample pitch, X/Z orientation and Y datum, and compares all 968 dry and 968 mixed C1 vertices to A03 triangle-plane floors. It also compares 32 original 32-byte wet corner records and all 22 dry/pond shared vertices. 10m quantization is not an assertion that all sub-tile terrain points or engineered surfaces match. There is no supported off-map player binding.
- The packaged runtime is exactly the original AGP1 admitted WASM `e2a69ebc…`, inside original ZIP `7ff375c8…`. The real M menu passes its read-only integer feet snapshot from the current scene; the iframe accepts only the expected local same-origin parent, explicit stage and context/source/coordinate pins. No URL marker, mock player, old notebook import or teleport. The white mark is the **paused position on map open**, not a live GPS feed. It is absent for unsupported data, no host, or outside the 16 matched C1 tiles.
- The light tile grid denotes verified natural coverage, **not** where you can walk. The orange dashed line is the 13 original source street centerlines from pinned pond input, not a fully paved route or generated navigation. The cyan line is the source-planned dry approach to the pond viewpoint, not permission to traverse the whole shore. Prior AGP1 route evidence walked the same approach and back but followed normal tolerance; this map is not a second run of all legs. Houses, elevated floors, transport network, historical timeline, and full city routes are not rendered. Outside the highlighted area the source's physical atlas remains look-only, no statement about playable limits.

## Build and verify

Use the original `STRATA-AGP1-city-to-pond.zip` from the exact AGP1 browser evidence, paired with `nature_wasm.wasm` from A03 artifact [15611285551](https://github.com/Vasysik/strata/actions/runs/46893581618/artifacts/15611285551). Build from this directory into a fresh output directory (both SHA-256 checked automatically):

```sh
python3 build-west-atlas.py /path/STRATA-AGP1-city-to-pond.zip /path/nature_wasm.wasm /tmp/strata-aw2
python3 /tmp/strata-aw2/START_UNIFIED.py
# launch the displayed loopback URL and enter the world; M opens the map.
node check-west-atlas.mjs /tmp/strata-aw2 /path/to/chromium /tmp/strata-aw2-evidence
```

The generated package adds 10 local map assets under `player/terrain` and updates the launcher pins plus one UI-only world callback. No new save schema or network capability. Rollback: use the untouched original archive or discard the derivative. Browser test and evidence refer exclusively to this branch's local derivative, not newly combined or published packages.

 
Evidence: [Chromium browser receipt](./aw2-browser.json) · [M menu screenshot](./aw2-map-open.jpg). Test changes the marker by walking in the separate runtime and re-opening M; the overlay and buttons do not move the character. The screenshot documents this map feature, not the scope of the whole game.
