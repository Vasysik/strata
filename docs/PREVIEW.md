# Browser preview / GitHub Pages

Owner setup once: Settings → Pages → Build and deployment → Source: GitHub Actions. Merge the reviewed preview workflow, then the main push builds and publishes the browser demo. If required, manually run STRATA browser preview on main and approve the github-pages environment deployment. Expected address: https://vasysik.github.io/strata/ . Confirm the actual deployment URL from Actions before declaring live.

- / : latest successfully deployed reviewed main browser build.
- /standalone.html : preserved experimental single-file prototype.
- /build.json : commit and stage metadata.
- PR builds: downloadable strata-browser-preview artifacts, not automatic public deploys.
- Build includes native Rust tests, WASM compile and actual Node WASM instantiation. It does not replace A11 browser or integration acceptance.
- Failed build blocks deploy; last successful site remains.
- Pages is static HTTPS hosting, not a Rust server or a permanent TURN/signaling/storage node. Current game is a legacy prototype, not C1 or verified global multiplayer.
- No pull_request_target, no deploy credentials in PR builds, no direct publication of unreviewed experiment code. Later publish reviewed experiment viewers at /experiments/aNN/ via separate approved main changes; native network tests stay in CI or independent hosts. Never publish keys, internal data or storage logs.
- When the integrated client replaces the legacy prototype, update the build command, metadata and acceptance tests in a reviewed PR. Keep a working fallback until then.
