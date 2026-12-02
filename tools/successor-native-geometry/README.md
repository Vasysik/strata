# STRATA Native Exterior Worker

This isolated experiment evaluates a **source-only** input in Rust/WASM inside a real module Worker. It does not change any game entry, published file, physics, renderer, or existing AGC3 package. The HTML page only tests the typed Worker interface and does not display an alternative city.

The exact fixture exported at `f0c25e46` contains the A03 terrain tile and audited lot/street/epoch/assignment records for two actual diagonal parcels from #47. It contains no output vertices, triangle indices, collision solids, or construction model. Fixture transport SHA-256: `b27621a8729150c10158592d38538053a080cb30a032194da7fab1f56cec7818`.

The worker checks the source SHA; Rust also independently verifies the source and nested tile SHAs. Generation uses integer centimeters and exact reduced fractions with Euclidean floors in signed map coordinates. It ports the oriented plinth, wall/door/window bays, roofs, and the workshop’s raised roof monitor. The dry-terrain/grade and exact rational clipped support logic precedes the geometry. JSON is returned as transfer-owned canonical UTF-8 bytes, never A05/A07-ready bytes.

| Source grammar | Vertices | Triangles | Byte-identical original witness SHA-256 |
| --- | ---: | ---: | --- |
| 3-level panel housing | 656 | 328 | `6b6eaf2c1d6809b93895c6e35c9e03fd1542ac579e92c37ff7c733213d096692` |
| Concrete workshop + raised roof monitor | 372 | 186 | `fba999614f63d5912101a3bdbf62f2cc6d760256000c7e7e07db68c6f582a2f2` |

`reference.py CITY_CHECKOUT ORIGINAL_ZIP NATIVE_LOT_TSV WITNESS/` independently regenerates the source fixture and original-Python witnesses. Only `WITNESS/source.json` is staged with the web/WASM files. `expected-*.json` are test oracles, not assets, and must never be served.

With Rust 1.85.1 and the installed `wasm32-unknown-unknown` target:

```sh
cargo +1.85.1 run --locked --release --example parity -- WITNESS/source.json 0 /tmp/ordinary-housing.json
cmp WITNESS/expected-0.json /tmp/ordinary-housing.json
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown
```

The CI recipe checks both native witnesses and Chromium/Firefox module Workers over loopback, including repeated messages, an unknown parcel, and altered source bytes. There is no fallback geometry. This proves these two underlying visual grammars, not the AGC3 compact/slab/civic composition, compiled collision, terrain engineering, historical simulation, or offline service replacement. Reuse requires a versioned generic lot source schema and independent fixture parity before any live game integration.
