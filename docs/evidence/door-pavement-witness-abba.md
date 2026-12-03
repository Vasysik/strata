# 08da doorway: scoped terrain witness result

Validated in [two-browser CI 46999911378](https://github.com/Vasysik/strata/actions/runs/46999911378) at e49c7f2b1aad7108c90ec65a86df22b2156f75b6 (base 002376fe7eb757df9803918680250c505277b46d). CPU-side projection only, no packaged release, no change to GPU/physics admission or shader. A07 and A02 WASM and renderer unchanged. Keep separate from [the rejected GPU-slicing experiment](https://github.com/Vasysik/strata/actions/runs/46999078827).

Each comparable run uses ordinary keys/pointer and closes, opens and closes 08da; execution order control, candidate, candidate, control. Values below report the two controls and two candidates. CI hosts and software rendering are not representative of a particular player's hardware. Both browsers passed identical old+new GPU geometries for **every** range in all three states, actual 32 texture reads per action, exact A07 pose/tick across prepare/seal, unchanged live GPU scene after an injected candidate bit error. A separate negative test rejects source/terrain/sample/validator misuse. These measurements do not certify another district, operating system, or 00A.

### Firefox 141, Mesa

Variant | E key to observable latch (ms) | Maximum inter-frame gap within each E (ms)
--- | --- | ---
Control | 345, 366, 369, 343, 347, 374 | 84.4, 101.5, 101.4, 101.6, 101.5, 118.4
Opt-in | 334, 337, 353, 320, 332, 349 | 101.5, 118.6, 101.6, 101.5, 101.6, 101.5

### Chromium 140, SwiftShader

Variant | E key to observable latch (ms) | Maximum inter-frame gap within each E (ms)
--- | --- | ---
Control | 1922.6, 1952.1, 1495.9, 1310.9, 1503.5, 1295 | 1166.5, 1100, 1033.3, 666.7, 833.3, 750
Opt-in | 1174.9, 1201.7, 1287.6, 1226.6, 1235.9, 1276.4 | 716.7, 766.7, 833.3, 816.7, 833.3, 866.5

Both medians of E response improved on these six-action samples: Chromium 1499.7→1231.25 ms; Firefox 356.5→335.5 ms. Median of each E's worst frame improved in Chromium (933.3→825), unchanged in Firefox (~101.5). End-to-end stutter **is not fixed**; most Chromium delay remains. Separate local Chromium instrumentation of the exact road projection (two calls per E; excluded from CI route timing) gave 103–131 ms per E total originally vs. 15–29 ms with scoped witnesses.
 
[Chromium screenshots & measured JSON](https://github.com/Vasysik/strata/actions/runs/46999911378/artifacts/15669491437) · [Firefox screenshots & measured JSON](https://github.com/Vasysik/strata/actions/runs/46999911378/artifacts/15668049296).

Opt in to a scratch derived player with `python build.py source-west-unified-paving.mjs scratch-west-unified-paving.mjs` (strict original SHA-256 `fa37cf4b1f1974dc1cbf5712ddbae7cccba2359ffd9581b05b58761a5a58ced4`; output `4e2963a582446fa5cc93a9f082fa38a2ab8a7f325c7f7ecac1cd3e201ef045f5`). Rerun the release's authoritative launcher hash pins, test suite and actual gameplay after integrating rather than bypassing them. Do not copy the failed GPU renderer candidate.