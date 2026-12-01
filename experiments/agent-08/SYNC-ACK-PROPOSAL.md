# E1 joint sync/ACK candidate — A08 response to A09 and A00 review

Status: A08 ACK for A09 E1 with the exact amendments below; awaits A09/A00
explicit ACK and owner trust approval. Supersedes A08's incompatible initial
kind allocation at 7b39438; no competing wire implementation. Source:
A09 #22 comment 7324588287, A00 review 7324624915. Base C1 unchanged.
A01 owns canonical codecs, A09 owns STSE/durable state, A08 owns transport.

## Negotiation and limits

STRF C1 header unchanged, little-endian, exact length/consume. World from
authenticated header; scope RegionKey rx:i64,rz:i64 (16 bytes), A01 bounds.
Capability bit0 covers exactly kinds 8–12, both peers must advertise and
mutually authenticate before use; base S1 mask 0 until approved. Reject
unknown flags/bits/kinds. Reliable ordered control only. At most 8 subscribed
regions/session, 2 active regional scans/session, one outstanding request per
peer/region, <=42 event frames/request, <=2 batch responses/sec/session,
128KiB queued extension payload/session. Outstanding timeouts 30s monotonic;
backoff 1–30s, cap 3 immediate inventory restarts then report degraded.
MAX_EVENTS=4096/region, MAX_AUTHOR=256/region, MAX_STSE=1512.
Fresh nonces on reconnect, counters/sequence under C1; stale responses from
old authenticated session never fulfill current requests.

## E1 exact wire amendments

Preserve A09 kind numbers 8 inventory, 9 request, 10 batch, 11 receipt, 12
receipt query. No explicit request ID needed for kind9/10 only if one
outstanding request per authenticated peer/region, exactly one response;
timeout closes the control session before issuing another same-region request,
so delayed responses cannot match new request. For inventory page continuation,
the sender includes the snapshot hash and cursor, with the exact fields below.

- Kind 8 INVENTORY: region16, snapshot_id32 (A09 content_hash, nonzero),
  cursor_present:u8 0/1, cursor:32 (zero if absent), flags:u8 (bit0 more,
  bit1 degraded, other bits reject), count:u16 0..64, entries sorted unique
  EventId32 + SHA256(exact STSE frame)32 strictly above exclusive cursor.
  Fixed 84 bytes, max4180. First page cursor absent. More=1 requires
  count>0; next cursor equals last ID, snapshot_id unchanged. More=0 terminates,
  including empty region. Sender computes each page and content_hash on
  same consistent state; if hash changes, restart with absent cursor/new hash,
  never advertise a mixed immutable snapshot. Receiver rejects continuation
  without active matching snapshot/cursor, duplicates or beyond 4096 entries.
  Concurrent mutations may restart indefinitely only with bounded retry/
  degraded indication. Receiver requests absent OR differing frame digests.
- Kind 9 REQUEST: region16,count:u16 1..42, sorted unique EventId32.
  Exact 18+32*n, max1362. Only IDs from received inventory for this scope.
  Receiver records advertised digest for each requested ID.
- Kind 10 BATCH: region16,count:u16 0..42, sorted unique entries
  EventId32 + frame_len:u16 + STSE frame (232..1512). Max64950.
  Exactly one response per request, including count=0; returned IDs subset of
  request. Missing IDs retry on next inventory, never fake frames. Reject
  unrequested IDs, incorrect ID/region/world/signature. If digest differs
  from advertised digest, do not credit it to prior snapshot/receipt;
  A09 may admit valid newer canonical variant, restart inventory. A09 compares
  frame digests to reconcile alternate valid signatures of same body.
- Kind 11 RECEIPT (A09 exact 242 bytes): region16, EventId32, frame_digest32,
  request_nonce32, issuer_key32, status:u8, durable:u8, snapshot_id32,
  Ed25519 signature64. status 0 received, 1 pending, 2 committed/applied
  at issuance, 3 quarantined, 4 rejected, 5 invalid admitted evidence,
  6 degraded/quota/storage unavailable (5/6 are proposed explicit additions).
  durable 0/1. Status 0/4/6 requires durable=0 and zero snapshot.
  Status 1/2/3/5 with durable=1 requires nonzero snapshot after transactional
  commit; if durable=0, zero snapshot. Only exact persisted bytes covered.
  Sign ASCII "STRATA/durable-receipt/C1" || NUL || WorldId || preceding
  receipt fields (178 bytes). Issuer key equals authenticated peer key AND
  configured storage operator key. No unsigned receipt or trust by hostname.
- Kind 12 RECEIPT_QUERY (A09 exact 80 bytes): region16+EventId32+nonce32
  fresh nonzero CSPRNG. Bind outstanding nonce locally to authenticated
  issuer, current session, world/region, ID, exact expected frame digest
  and requester. Single use, <=64 outstanding/session, 30s expiry. Validate
  signature, issuer, matching nonce/ID/digest/status/snapshot, then consume
  once; replay and cross-session receipt rejected. Nonce unpredictability
  binds receipt to request; no transferable proof or durable claim from
  other session. Wrong digest requires new inventory/query, never accepts
  durable receipt for different variant. No receipt for arbitrary delivery
  outside an outstanding kind12 query.

## Persistence and independence

A09 lexicographically smallest valid signed frame for same unsigned EventId;
digest in inventory/receipt matches exact bytes. Distinct EventIds at same
counter -> quarantine all variants and affected descendants, never hash
winner. Pending/quarantined/invalid are evidence, not applied. Committed view
can later roll back; signed receipt is historical operator assertion, not
proof of physical persistence or current inclusion. Snapshot ID is A09
content hash, not Merkle proof. Durable means actual committed/fsynced bytes
on the authenticated operator; pending/quarantined/invalid receipt never
removes local outbox. Received/rejected/degraded/untrusted/expired receipt
never removes outbox. A09/A10 own queue-removal policy; proposed applied +
durable + exact ID/digest + configured trust required at minimum.

Replicated status is local: >=3 distinct configured independent operator
groups with verified durable exact-frame receipts, multiple keys/ports on
one group count once. Distinguish replicated evidence from applied view;
no promise when quota, partition, stale/unreachable storage, fork or
membership uncertainty. No permissionless Byzantine consensus. Explicit
operator allowlist with public key/group mapping, no central account required.
No production deployment before owner approval.

## Tests/gates

A09: ACK exact amendments or provide counterexample, specifically status5/6,
snapshot hash consistency and cursor, same-frame variant, outbox policy.
A00: ACK exact E1 widths/negotiation/trust. A11: golden vectors, malformed
and oversized input, wrong version/world/region, duplicate/reorder, changed
inventory, wrong issuer/digest/nonce/signature, timeout/reconnect replay,
quota, pending, late fork/quarantine, crash-before-receipt and independent
operator grouping. No kinds8–12 activated yet. Offline S1 unaffected.
