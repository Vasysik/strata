# Regional physical atlas / ATLAS-AW1 (noncanonical development adapter)

This optional browser view is a map **of the pinned A03 natural terrain**. It is not a map of the frozen 004 world or an installed feature in the playable release. It does not substitute for the actual game. Nothing is published or changed on main.

## What appears on the sheet

- On-demand 4×4 km regions generated from `openGroundRegions` in a dedicated module worker (sha-pinned WASM, fixed DEV seed/context from [the upstream adapter](../REGION-GROUND.md)). No exported region files or fallback imagery. Drag, wheel about the pointer, arrow/zoom buttons, keyboard controls, direct signed region entry, click to inspect the height of the actual A03 triangle in centimetres.
- Hypsometric tint, shaded relief and 25 m contour bands are display encodings of the same piecewise-linear ground. No secondary height function or visual water smoothing. Grid spacing of the **source** is 100 m; this does not add finer source relief.
- Standing water is projected from the source rational shoreline triangles (subtract integer origin before float conversion). Watercourse lines use actual half-open source-owned downstream edges, shown at symbolic linewidth. A 110 m viewport halo covers off-screen owners of crossing edges. A corner or stepped channel is the source routing at its true resolution, not evidence for a surveyed bed. Hydro toggle and point readout are separate; switching a drawing layer does not alter source measurements.
- At most one upstream request in flight. Pan replaces the demand queue, out-of-view completions are discarded, a 48-region LRU holds reusable rasters/source bytes/symbols. Longest view dimension bounded to 2–12 km; panning within the source's supported signed domain is independent of historical exports. Finite, no wrapping: each level-0 coordinate per axis from −2,474,993 through +2,474,992 inclusive. Failed/missing WASM is a visible error; no synthesized tile is reported as ready.
- Local readout is natural ground, not engineered elevations or physics recovery. No claims about river passability, culverts, artificial impoundment, historical routes, or occupied development. Source warning flags are retained (inspection record title). The archive, towns, roads, rail, historical layers, physical movement, position synchronization and far LOD are not present in this slice. **The host must not present this as a map of its buildings or waterworks.**

## Run and integrate

From the exact #45 x86 artifact [15611285551](https://github.com/Vasysik/strata/actions/runs/46893581618/artifacts/15611285551), extract the original `nature_wasm.wasm` next to `../region-ground.mjs`, not into this subdirectory. Accepted x86 WASM SHA-256 `80174742bf496cb80bb8f68145cf5d065a20ca96835281ef83cb5d2eb1895fa5`; the separately pinned ARM output was not exercised here. Serve **the parent directory** over loopback or HTTPS:

```sh
# from experiments/agent-03/nature-successor/
python3 -m http.server 8765 --bind 127.0.0.1
# open http://127.0.0.1:8765/atlas/index.html
```

Optional A10 handoff: the URL accepts a pair of signed absolute integer **centimetres**, e.g. `atlas/index.html?x_cm=1599000&z_cm=1810000`. It only sets the map center on opening. If the caller's world context is not `79dca800f5b26597ecb39b7cc487d525a1154a1d662cb798856e8cb0e8b7c17d`, do not use that position. No fake live marker. Invalid coordinates fail visibly. In the actual host, reuse the common A03 coordinator for both map and movement, preferably keying demand by context + level + rx/rz: this preview worker is not to become a competing game scene graph. Add overlays only when their provenance/coordinate bindings match.

## Reproduce the acceptance check

Node 22+, Playwright and a working Chromium. No remote server, game data service or external basemap needed during the check. From this directory:

```sh
node check-atlas.mjs /path/to/nature_wasm.wasm /path/to/chromium /tmp/strata-atlas-evidence
```

The test uses the real browser page with physical pointer drag, off-center wheel zoom, measurements and a water-layer toggle. Source truth comes from a fresh native-format A03 WASM instance and direct barycentric evaluation of actual triangle indices, not a second generator, DOM setter or screenshot fixture. It checks the signed bounds, limits at both edges, the full shared seam, exact ownership coordinates + height/water source hashes, output equality after changing request order, and fail-closed handling of an altered WASM. See [the recorded receipt](./atlas-browser-check.json) and [actual review screenshot](./atlas-regional.jpg). The screenshot is an atlas view, **not gameplay proof**. Rollback: discard this optional directory; predecessor, public build and identities are unchanged.

