# Multi-region notebook for the city runtime (P7-05, P8-11)

New adapter only; accepted A09 eb5dce2 files, C1, world 004 and producer data unchanged. Integrate `web/world-notebook.mjs` next to exact verified `outbox.mjs` and `strata_a09_signed_log.wasm` in A10 storage directory; use the existing official external manifest, generator and parameter bytes and expected WorldId from reviewed bundle. No new genesis, no alternate signer, no separate DB.

```js
import {WorldNotebook} from './storage/world-notebook.mjs';
const notebook = await WorldNotebook.open({
  manifest, generator, parameters, expectedWorld,
  initialPosition: actualFeet.map(BigInt)
});
// After A10 validates physical visit and player input:
const event = await notebook.append(actualFeet.map(BigInt), text, 1); // 2 = marker
const current = await notebook.readRegion([rxBigInt, rzBigInt]);
const page = await notebook.regions(null, 32); // page.next -> next opaque cursor
notebook.close();
```

All entries retain exact signed frame, EventId, author, decimal counter, predecessor, kind/op, region, pending and replicated=0. Existing region-local identities remain distinct; no global identity migration/seed export/recovery claim, no cross-region counter requirement. Signed 004 history is readable without migration. Each append uses exact accepted transaction and quotas. Catalogue pages max 64 keys, per-region reads max 256 events, no global all-history scan; cursor order is IDB order, not geographic; concurrent changes may require refresh. Existing accepted per-scope quota applies, total storage bounded by browser quota, no eviction/automatic cleanup. Caller retains physical authorization and text projection; A09 checks canonical scope/position/signature, not whether player visited. No E1/transport, production trust unchanged. New city candidate can supply its approved C1 manifest when owner approves it; no official successor generated here.

Test on exact actual A10 artifact 15554383794 (site build e9991979) uses real Chromium and Firefox, exact original game files and accepted A09, serves only new adapter through test route. Seven events in three regions (extra points are coordinate boundary tests, not actual travel); old/new API compatibility, game loads old-format region0 notes on reload, same-region concurrent counter, bounded pagination, wrong world/commitment/out-of-range rejection and isolated west tamper. Not a claim that the new facade is shipped or a multi-building route is playable. A10 needs to replace apartment-only notebook gating with physical visit logic; this module is the handoff contract. A10's own real route failure remains open. No backlog closure before review.
