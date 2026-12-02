# Development-only raw record admission (A07 / DEV-CITY-v1)

A01 codec pinned exactly 6ca5d952ff516030e6efe0f88d2a5964eb4bdb3d (#40).
No C1 code copied, no new canonical record type, no official WorldId. This
separate integration crate is compiled against the A01 checkout, not a fork.
The old AS07 v1/v2 same-world APIs remain unchanged. No generator/renderer.

A10 import `openDevelopmentPhysics` from development-physics.mjs. Supply both
WASM binaries, exact A01 context.bin, independently pinned contextId/sourceWorld,
and canonicalWorld:false. Caller verifies exact A05 source catalog and A03
terrain catalog, original genesis and context city/grammar commitments.

Window: revision (positive u32), origin/spawn (global integer cm), plans
array of {hash,bytes:Uint8Array,colliders:[{hash,bytes:Uint8Array}]}, tiles
array {chunk:[cx,cz],hash,bytes:Uint8Array}. Hash fields are the independently
expected DEV type4/type7 or original C1 type10 record digests, not bare SHA of
the payload. Use exact A05 buildings.tsv and colliders.tsv + colliders.pack
from verified producer package, not components.tsv as authority. A05 supplies
complete plan per near set and source membership per chunk. Deduplicate references
to the same plan before admission, reject repeated IDs/owners/components.

A02 inactive near audit catalog:
{canonicalWorld:false,contextId,sourceWorld,planHashes:[exact loaded DEV plan
hashes],tileHashes:{"cx,cz":exact original C1 natural hash}}.
No far LOD or decorative road mesh added to collision set. Roads follow A03
original natural triangle surface, no duplicate road collider. Empty plan
array is valid; missing tile is not. JS compares exact sets with the audit.
Rust A01 decodes original context, plan, collider and terrain records, compares
all expected source hashes, checks complete one-per-component collider closure,
global duplicate IDs and active parcel ownership, validates natural layer and
final epoch. Alternative collider origin is projected to the plan origin only
after A01 verifies global AABB equality. Source world and hashes remain original.
AD07 is a private verified projection envelope, distinct from AS07; not a new
canonical encoding. A07 retains terrain source identity across staged commits.

Load once using loadDistrict(window,catalog). Prepare GPU first, then
prepareDistrict(window,actualInactiveAuditCatalog), pause physical ticks, call
validateDistrict(revision), synchronously commit GPU then commitDistrict(revision)
and provider, no yield. Failed stage abort both; if unexpected failure after GPU
commit, suspend until coordinated reload. Stale token, invalid geometry, missing
support or context switch rejected; no position writes. No E1/official network
manifest or cross-world persistence. Original A07 physics and camera unchanged.
No need to send raw AD07 or DVA1 over network; both are internal transports.

The exact A01 integration crate lives under integration/dev-admission. CI checks
out A01 at the pinned revision into .a01-codec; the standalone lock uses the
exact upstream dependency versions. The actual road-only diagnostic uses
strict revised A04 handoff and original 004 natural terrain. It does NOT prove
live GPU swap or actual building traversal; the regression catalog is producer
provenance, explicitly not a GPU audit. Await A05 actual source closure for
multi-building route and A02 dual-context near catalog. P1-13/P1-14/P2-11/P4-18
remain open. Rollback: use previous frozen #43 bde3edf pair and 004.
