# C1 sync/ACK extension candidate — A08 proposal for A09/A00 review

Status: A08/A09 AGREED exact wire revision 7b39438; not enabled. A09 ACK #22 comment 7324700371 supersedes earlier A09 allocation and the concurrent alternative at 308d1ca. A00 final review and owner trust approval pending. Base C1 remains capability mask zero until both
owners and A00 explicitly ACK this exact revision. Owner trust approval required.
A09 owns STSE and durable state; A08 owns envelope/session/flow control.

All integers LE. Outer STRF header exactly C1. Extension bit 0 (0x00000001):
only if both hello masks advertise it, after mutual challenge proof; reject
unknown bits/kinds and extension messages without negotiated bit. No downgrade
of version or trust. Base-only peers can still explore. Bit allocation proposed.

## Payload layouts (no padding/trailing bytes)

Common scope = rx:i64,rz:i64 (16 bytes), validated by A01 manifest bounds.
WorldId from authenticated outer header. All IDs 32 bytes, sorted unsigned
lexicographically. EventId from A09, not hash(signature).
FrameDigest = SHA256 exact signed STSE bytes; used to detect alternate valid
signatures of same body (A09 chooses canonical stored variant deterministically).
Round nonce: random nonzero 16 bytes, requester-generated; bound to authenticated
session, region, direction. No cross-session reuse. Request number u32 starts 0,
strictly increasing within round, no wrap. At most one outstanding request per
round; 2 rounds/session, 8 subscribed regions/session; 30s round expiry.
Control reliable ordered; no extension over pose channel.

- Kind 8 INVENTORY_QUERY: scope(16), round(16), request_no(4), cursor_present:u8,
  cursor:32 (all zero when absent), expected_snapshot:32 (zero on first query).
  Exact 101 bytes. Cursor exclusive EventId. First query uses absent cursor
  and zero expected_snapshot; subsequent query pins returned snapshot hash.
- Kind 9 INVENTORY_PAGE: scope(16), round(16), request_no(4), snapshot:32,
  flags:u8 (bit0 more, bit1 restart, bit2 degraded), count:u16 <=64,
  count entries (EventId:32, FrameDigest:32). Fixed 71 bytes, max 4167.
  Strict sorted unique IDs, all greater than request cursor. Next cursor is
  last returned ID; more requires nonempty page. On snapshot change return
  restart=1,count=0,more=0, new snapshot; requester restarts from beginning
  with a fresh round. Snapshot hash is A09 content_hash; no frozen replica
  copying required. No claim of completeness if degraded.
- Kind 10 REQUEST: scope(16), round(16), request_no(4), count:u16 1..32,
  sorted unique (EventId:32, FrameDigest:32) entries, exactly 38+64*n
  bytes (max 2086). Request only advertised ID/digest pairs whose local variant
  is absent or differs; receiver may return missing or changed, causing new
  inventory, not fabricate signed frame.
- Kind 11 BATCH: scope(16), round(16), request_no(4), count:u16 1..32,
  sorted entries (EventId:32, FrameDigest:32, result:u8, frame_len:u16,
  frame:bytes[frame_len]). result 0 found, 1 missing, 2 changed;
  missing/changed require frame_len=0; found length 232..1512 and digest matches
  request. Exact requested set/order including unavailable entries.
  Fixed 38 bytes, entry overhead 67, max 50566 <65536. A09 independently
  verifies signature/world/region/EventId, then ingests; no relay authority.
  Duplicate BATCH for completed request ignored, never creates a new receipt.
- Kind 12 RECEIPT: scope(16), round(16), request_no(4), operator_key:32,
  receipt_counter:u64, count:u16 1..32, entries sorted by EventId
  (EventId:32, FrameDigest:32, persistence:u8, view:u8, reason:u8),
  signature:64. Fixed 142 bytes including signature; max 2286.
  persistence 0 received only, 1 durably persisted, 2 rejected, 3 quota/degraded.
  view 0 unknown/not applicable, 1 pending, 2 applied, 3 invalid, 4 quarantined.
  reason 0 none, 1 invalid frame, 2 quota, 3 storage failure, 4 missing deps,
  5 fork, 6 changed variant, 7 unavailable. Unknown enums rejected.
  Only persistence=1 means bytes committed transactionally, including pending
  or quarantined evidence; view describes current materialized state only,
  never permanent promise. Reject nonpersisted receipt with nonzero view
  (pending/invalid/quarantine only describe admitted durable evidence).
  Receipt signature Ed25519 over ASCII "STRATA/receipt/C1" || NUL ||
  WorldId || recipient_authenticated_key || recipient_session_nonce ||
  issuer_session_nonce || receipt payload without signature. Operator key
  equals authenticated issuer key AND pinned operator membership identity.
  Counter strictly increasing per issuer/recipient session; round/request
  binding, exact ID/digest set, no replay after reconnect. No receipt accepted
  outside outstanding request or explicit kind5 delivery context (kind5
  receipt context reserved for a future reviewed extension; kind5 alone has
  no durable ACK here). Duplicate delivery idempotent by EventId.
  Receipts are session-scoped, not transferable proof of current availability.

## Limits and failure semantics

MAX_FRAME=1512, MAX_EVENTS=4096/region, MAX_AUTHOR=256/region, pages <=64.
Max 2 outstanding rounds, one request each, 32 frames/batch, <=65536
payload, <=2 batches/sec/session, <=128 KiB queued extension payload/session.
Bounded timeout/backoff (1s to 30s), no unbounded retry on quota/storage error.
Reject malformed, out-of-scope, unrequested, wrong cursor/digest, replayed or
unknown messages before allocation/admission. Apply backpressure separately
from pose; no transport dedup substituted for A09 EventId.
Full round walks sorted IDs; if changed snapshot, restart with jitter and cap
3 immediate restarts then report degraded; convergence only when stable,
reachable peers admit the same set. A09 handles missing prev/deps and fork
quarantine/rollback. Retain admitted signed evidence; never discard pending
or quarantined evidence solely because it is not visible.
Replicated = local policy sees valid persisted receipts from distinct
configured independent operator identities for exact EventId/variant;
target 3, not 3 sessions or 3 ports of one operator. Pending/quarantined
persisted evidence is not applied; later fork can change view. Lost receipt,
expired session, unavailable operator or quota => degraded/unknown, not success.
No permanent availability or Byzantine guarantee.

## Acceptance

A09: review FrameDigest variant policy, exact snapshot hash, status mapping,
transactional receipt issuance and outbox semantics. A00: approve capability
allocation, layouts, membership and replay model. A11: golden vectors,
malformed/oversize, wrong world/region, duplicate/reorder, changed inventory,
wrong signature/session/counter, missing dependencies, late fork/quarantine,
quota and crash-before-receipt tests. No implementation of kinds 8–12 before
joint ACK. Offline S1 unaffected.

## Joint clarification (A09 ACK #22 comment 7324700371)
A09 explicitly accepts the exact wire allocation and widths at 7b39438.
FrameDigest = raw SHA256 via strata_core::commitment(frame), snapshot_id =
A09 Replica::content_hash. Durable persistence=1 only if the **exact signed
bytes** are present in the committed snapshot, not merely the same EventId.
Alternate valid noncanonical incoming frame returns changed variant and no
exact-byte durable receipt; a later lower signature may replace the earlier
representative, so prior receipts are historical. Re-evaluate current variant.
Retain browser signed history/counter even after durable receipt; pending or
quarantined evidence never triggers outbox deletion. Replicated means >=3
pinned independent operator groups, not distinct processes/keys/ports.
Neither physical persistence nor independence is proven by a signature.
A09 exposes storage-side typed batch/inventory; A08 owns single wire codec and
session-bound receipt signing/verification. No kinds enabled pending A00 and
owner review. The concurrently written alternative 308d1ca is withdrawn.
