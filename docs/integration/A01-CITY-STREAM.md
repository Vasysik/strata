# A01 world-stream runtime (successor development only)

This is a non-authoritative runtime adapter for P1-02/P1-09/P4-18, not a city generator.
A04 produces lots/history, A03 terrain, A05 buildings, A02 rendering, A07 physics.
004 remains pinned to the original source closure; never rebuild its genesis using
this branch. No new official WorldId. No new dependency or canonical type.

Build with Rust 1.85.1: `cargo build --locked --release -p strata-web --target wasm32-unknown-unknown`.
Stage the resulting `strata_web.wasm` and `crates/strata-web/www/world-stream.mjs`
in A10's game package. Initialize with actual external manifest/generator/params
and expected WorldId. The Rust session verifies commitments; inputs are consumed
synchronously and JS copies output before another mutating WASM call.
Call `runtime.parcelChunks(expectedC1Hash, parcelBytes)` to map authentic
half-open parcel footprints to chunk IDs. A04/A05 retain semantic IDs and determine
what is built. No inference from mere geometric overlap.

```js
import {openWorldRuntime, createChunkStream, fetchTile} from './world-stream.mjs';
const world = await openWorldRuntime(wasmBytes, {worldId, manifest, generator, parameters});
const stream = createChunkStream(world, {
  expectedHash: request => verifiedCatalog.get(key(request)).hash,
  getTile: (request, {signal}) => fetchTile(verifiedCatalog.get(key(request)).url, {signal}),
  maxInflight: 4
});
// Coordinates from canonical A07 feet (signed i64 BigInt centimeters):
stream.update(feetX, feetZ, 2, finalEpoch, 1);
const status = stream.snapshot();
const admitted = stream.tiles(); // exact canonical records, ordered by proximity
```

The catalog must be independent, immutable, world/epoch/layer-bound and verified
by the producer/packager; a server must not vouch for its own tile bytes. Missing
or invalid records remain missing, never fabricated. For moving player integrate
the admitted set into A02/A07; block entering unloaded collision space, evict GPU
resources and collider references only at a safe atomic scene boundary. Keep
the current playable scene until the replacement is ready; this adapter alone
does not implement physics scene swaps or generation of a new city.

Runtime bounds: radius 0..8, at most 289 complete tiles (305473 canonical bytes),
1..8 in-flight operations, 1057-byte fixed tile reads. BigInt i64 coordinates;
negative floor and stable priorities via Rust. On leaving a window requests are
aborted and late completion rejected. Aborted operations still count until
settled; malicious providers cannot force unlimited pending jobs. Retry is
explicit. At C1 world edges only complete representable tiles are returned.
Parcel coverage over 289 chunks fails explicitly (larger facilities need
reviewed partitioning), never silently truncates. No LOD policy or GPU cache
here: A03/A02 own that contract.

ABI v1 (runtime only): open package expected WorldId[32], manifest[160],
generator length u32 LE, params length u32 LE, generator then params;
each doc <=2 MiB. reserve allocates owned input; open consumes and clears active
world on failure. plan accepts two i64 and u32 radius. tile consumes expected
C1 hash + exact record, checks key/epoch/layer and hash using existing codec.
parcel consumes expected C1 hash + exact parcel bytes. Output rows 48 bytes:
cx i64 LE, cz i64 LE, C1 ChunkId[32]; no new canonical record.
Return codes 0 success, 1 input, 2 closed, 3 genesis, 4 commitment, 5 world,
6 coordinate, 7 limit, 8 record, 9 mismatch. Output invalidated on mutation.
Single-threaded browser adapter; separate WASM instance per world. No unsafe
memory dereference by Rust. Browser caller is trusted glue.

Own CI uses actual frozen 004 artifact 15547627902 (no generator invocation),
validates all 3200 actual natural records using compiled WASM and independent
catalog, selected parcel, negative/positive coordinates and stale cancellation.
Existing C1 4228-byte parity is retained. A11 reviews actual game integration
separately. No backlog closure solely from this runtime.
