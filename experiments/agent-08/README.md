# A08 P0-11 discovery / signaling experiment (draft)

No production protocol, no dependency on A09 durable messages, no deployment.
Rust 1.70+ native node (standard library only); JS browser glue for real WebRTC.
The C1 world is the exact A01 golden development manifest, not a released world.
Two independent processes hold ephemeral leases; clients register at both.
There is no node-to-node federation yet: discovery works when peers share at
least one bootstrap. No compulsory external STUN, TURN or account.

## Run locally
From this directory:
```sh
cargo test --locked
cargo build --locked
WORLD=921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e
./target/debug/strata-a08-spike 8081 "$WORLD"
# another terminal, same WORLD definition:
./target/debug/strata-a08-spike 8082 "$WORLD"
```
Open http://127.0.0.1:8081 in three Chromium windows (or three isolated contexts).
Connect all, move independently via arrows. Green squares only represent
received RTC poses, not synthetic players. JSON diagnostics report per-session
application payload characters (ASCII protocol, excludes headers/DTLS/ICE)
and last control-channel ping RTT in ms, not one-way latency or network bytes.
Kill node 8081, inspect node 8082 status and move. Restart 8081, observe leases
renew. Move >128 units away; return. Disconnect a browser; wait >12s.
For reproducible automation see smoke.py (requires Python Playwright and Chromium).
No fake results: Rust and end-to-end checks not executed in author environment.

## Experimental wire
POST text/plain, tab-delimited, prefix a08-v1, world (64 lower hex),
session ID (32 lower hex), private registration token (64 lower hex).
/lease adds integer x,z; response newline-delimited IDs (max eight).
/signal adds recipient, offer|answer, random transaction ID (32 hex),
base64 SDP (non-trickle ICE); /poll fetches one queued envelope.
Independent leases expire after 12s; 128 clients, 8 neighbors, 16 queued frames,
32KiB request, 8KiB headers, 16 concurrent connections, 12 requests/client/sec.
AOI uses 64-unit cells and adjacent cells, stable distance ties.
Only mutual nearest neighbors are allowed to signal, client caps union at 8.
A peer with a lower session ID initiates. Transaction IDs suppress duplicate
answers/offers on dual registration. Data channels: ordered reliable control
(hello, ping, pong); unordered maxRetransmits=0 pose with sequence and expiry,
512-char cap and 4KiB bufferedAmount backpressure. Failed attempts retry.
Browser session IDs/tokens are ephemeral, not signed identity or durable events.
No automatic migration to canonical framing until A00/A01/A09 approval.

## Security / limits
Loopback only, plain HTTP, limited localhost CORS, not suitable for deployment.
Local hostile clients can exhaust admission slots, spoof positions, or race
identity before first lease; tokens only authenticate subsequent requests to
each node and are not public keys. No network-wide Sybil protection.
Direct ICE can disclose client IP to the other peer. For relay-only enter your
own TURN server JSON (short-lived credentials) and select TURN-only. No
automatic direct-to-TURN fallback beyond ICE's candidate selection; TURN-only
and genuinely separate networks are untested. No WebSocket pose relay yet.
Partition can hide other players. No persistent edits or signed events.
Hotspot mutual-neighbor filtering can reduce connectivity; fairness and
stable topology across independent operators still need evaluation.
No server-side pose authority, no durable delivery guarantee across reconnect.
Node parser is experimental; replace with reviewed HTTP/TLS stack before
public use. No telemetry or asset dependencies. Project license undecided.

## Integration / acceptance
P0-11 remains open; P6-01,03–05,07–12,14–15 partial only.
A00/A01: confirm canonical world ID and bounded binary control envelope.
A09: own identity/signature schema and durable messages; no parallel schema here.
A11: run cargo test --locked, build and smoke.py with real Chromium, report
results, then inject loss/jitter and collect RTC getStats and packet capture.
Next: explicit relay fallback, actual cross-network TURN-only testing,
federation with bounded authenticated node membership and discovery, then
50-peer hotspot. Rollback: discard this isolated branch; main unchanged.
