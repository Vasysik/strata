# A08 P0-11 / P6 networking experiment (draft)

Scope: isolated experiment; no production deployment or accepted protocol release.
C1 ACK posted in #22. A01 owns canonical world generation, A09 owns signed durable events.
The lab uses A01's exact 160-byte golden development manifest and WorldId
`921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e`
from PR #14 @454139482bb88f7c4cc1cd3904351b191cbd9ea2, fixtures/vectors.txt.
It checks SHA-256("STRATA/world/C1" || NUL || manifest) at startup.
No silent fallback to the old ab fixture; no second canonical generator.

## Local run

Rust standard library only; Chromium with WebCrypto Ed25519 and WebRTC.
Run from experiments/agent-08:

```sh
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked
cargo build --locked
export WORLD=921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e
./target/debug/strata-a08-spike 8081 "$WORLD"
# another terminal, with the same WORLD:
./target/debug/strata-a08-spike 8082 "$WORLD"
```

Open http://127.0.0.1:8081 in three Chromium windows. Connect; arrows or map
click move a diagnostic point in meters (not A07 physics). Green points are
received authenticated RTC poses. Shut down one node and observe the other.
Set your own ICE servers as JSON, e.g. STUN/TURN URLs and temporary credentials,
or leave empty for local testing. Relay-only requires a configured TURN URL.
After ICE/negotiation failures, retries are bounded, backed off and switch
to TURN-only if configured. Explicit relay-only never falls back to direct.
No external STUN service is mandatory. Direct ICE can reveal peer IPs.

## One-hop federation experiment

The two nodes can discover and signal to players registered on different home
nodes without sharing browser tokens. Use the same randomly generated 32-byte
hex secret locally (never commit it); for example, generate with
`python3 -c 'import secrets; print(secrets.token_hex(32))'`.
Pass it through a local environment variable A08_FEDERATION_KEY to both
processes; configure A08_FEDERATION_PORT=8082 on node A and =8081 on B.
The endpoints are loopback-only. A client on A may configure B as an unavailable
second bootstrap (e.g. port 8089), and a client on B likewise; their actual
discovery and SDP then traverse the node link, not dual client registration.
Remote snapshots contain ID, x/z and remaining lease, not registration tokens.
One configured peer, at most 128 remote leases, remote freshness capped at 4s,
16 outgoing messages, no multi-hop forwarding; failed messages expire.
Operator trust is a shared secret over loopback HTTP; this is **not** production
operator authentication, TLS or permissionless membership. Trusted operators
can misrepresent discovery. Independent public operators require agreed trust,
TLS, replay protection, rate/admission and explicit owner deployment approval.

## Transport / C1 mapping

The discovery HTTP adapter remains experimental text a08-v1 with bounded
32 KiB request body, 8 KiB HTTP headers, 128 local clients, 8 nearest neighbors,
16 queued signals, 12 requests/client/sec, 12s local lease and 64m AOI cells.
The 16-byte random registration ID is the RTC session nonce. Separate secret
registration token authenticates HTTP lease/poll/signal locally; it is not
a public key or cross-operator credential. Discovery positions are bounded
integer meters; RTC PlayerPose uses canonical signed i64 centimeters.

RTC uses binary STRF 104-byte little-endian header with exact world/version,
kind/length/flags, author public key, session nonce and u64 sequence. Supported
kinds 1 hello (manifest + zero capability mask), 2 challenge, 3 Ed25519 proof,
4 pose, 6/7 ping/pong. Two-way proof uses the C1 domain and binds both public
keys, nonces, challenge and world/version. Both proofs are required before
accepting pose/control; control queue bounded 16, separate monotonic control
and pose transmit sequence counters, stale receive sequence dropped on current
channel, 20 pose messages/sec and 5s receive expiry. Pose record is exactly
141 bytes, validates author/session/world, stance, range and bounds; lab uses
y=0 and zero velocity/angles. No claim of anti-cheat or actual A07 integration.
Ephemeral per-start keys; no import/export, durable identity or key pinning
across browser starts; untrusted signaling can still substitute a first-contact
identity. A09 owns durable event verification; kind 5 and reserved sync/ACK
kinds are not enabled in the lab. No persistence or delivery guarantee.
No WebSocket application-pose relay; retry via configured TURN only.

## Test and evidence

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
A08_EVIDENCE_DIR="$PWD/evidence" python3 smoke.py
```

The smoke includes three real Chromium contexts and two processes, bootstrap
loss, AOI exit/rejoin and lease expiry. Then two single-home clients on A and
one on B; a local forwarding proxy on each node link cuts/restores inter-node
HTTP traffic while both processes remain alive. Test requires remote
visibility to expire and then re-authenticate without changing browser session
IDs; saves real screenshot and JSON only after successful recovery. This is
a controlled discovery/signaling partition, not a physical network partition
or measured packet loss. getStats reports selected ICE candidate types, bytes
and RTT (if exposed); no IP addresses in diagnostics. Application byte counts
exclude HTTP, ICE, DTLS and SCTP overhead. No throughput/Internet/TURN claim.

Observed **old SHA** 3dac0f2: A11 job
https://github.com/Vasysik/strata/actions/runs/46730327371/job/142939595434
native build, six tests, clippy and JS syntax passed; fmt failed.
Three browsers had two active peers each; after first bootstrap loss, all
still had two peers and ping RTT 1/3/1 ms on one runner. Not C1 evidence.
The exact CI rustfmt diff was applied in 92fe31d; subsequent Rust changes
need strict formatting, compile and lint checks on current head.
The C1 binary codec was exercised in JS isolate on cd67313: 141-byte pose,
245-byte pose frame, 112-byte ping, nine rejected malformed header variants,
stale sequence drop, bad stance rejection. Crypto/browser not executed there.
New federation, crypto handshake and smoke must run on updated A11 pinned SHA.

## Pages and integration

web/index.html uses a relative client.js path and can be copied to a static
Pages demo directory. It does not host signaling, TURN or a node. Current
loopback Rust server only accepts localhost CORS; HTTPS public Pages usage
requires an explicitly configured origin and owner-approved HTTPS reverse proxy
or appropriate local browser access. Do not deploy experimental plain HTTP
to public networks. See A00/A01/A09 contract review #22/#14/#19, A11 #21.
No P0-11 or P6 acceptance gate closed. Next: verify current SHA CI, independent
hosts and forced TURN, packet-loss/latency/traffic measurements, then authenticated
multi-operator federation and A09 durable sync/ACK integration.

## Iteration 3 — C1, E1, integration bridge and deployment candidate

A11 snapshot 94ebcb3: eight native tests, build, strict clippy and JS parse PASS;
rustfmt failed in two exact places and network-smoke failed on initial
"Disconnected" before federation. Job:
https://github.com/Vasysik/strata/actions/runs/46734094619/job/142953315400
Both formatting diffs applied. Startup errors are now retained rather than
overwritten every animation frame; smoke captures page/console errors and
fails explicitly on startup failure. Root cause still unverified.
C1 RTC uses fresh per-channel nonces and per-channel seq starting at 0; stable
registration ID is separate from authentication nonce. Premature unreliable
pose packets are dropped before auth. Local Node WebCrypto independent
transcript check passed both Ed25519 directions, wrong nonce/challenge
rejection, nonextractable private key and 32/64-byte key/signature sizes.
Not a real browser handshake or evidence for current node build.

A08/A09 agreed exact E1 candidate 7b39438 in #22 (A09 ACK 7324700371,
A08 confirmation 7324807465); see SYNC-ACK-PROPOSAL.md. A00 final review and
owner trust approval still pending. No kinds 8–12 activated. Kind5 in game
mode can send independently A09-verified STSE over authenticated RTC;
receiving bytes is NOT durable admission, applied state, or receipt.

### Staged canonical integration (A11)
With exact clean checkouts of A01 0445e34, A07 f5d5496 and A09 deeddf6:
```sh
rustup target add wasm32-unknown-unknown --toolchain 1.85.1
python3 integration/stage.py --a01 /path/a01 --a07 /path/a07 --a09 /path/a09 --out /tmp/a08-stage
python3 integration/browser.py /tmp/a08-stage
```
Stage generates an integration Cargo.lock candidate (CI must capture/review
before production), links actual shared Manifest/PlayerPose codec, A07
PoseSample and A09 SignedEvent validator, exports a native A07 sample and
exact A09 golden STSE, tests bad signature, builds WASM. Browser test loads
the built WASM and uses actual three-client RTC, sends the exact signed frame,
checks received EventId, and tests node loss. It does not imply durable
replication or real S1 geometry. Not yet executed on this head.

### A10 integration
Load client.js (no lab DOM needed) and codec.js, then instantiate staged WASM
with loadStrataNetworkCodec(relativeUrl). Call
StrataNetwork.connect({manifest:Uint8Array,world:hex64,codec,endpoints:[urlA,urlB],
iceServers:[],relayOnly:false,onEvent:(bytes,eventId)=>...}).
submitPose({tick,feet:[x,y,z],yaw,pitch,velocity:[vx,vy,vz],stance}) accepts A07
PoseSample in canonical centimeters/centidegrees, integer tick/positions
(BigInt or safe integer); it never creates fallback physics in game mode.
snapshot() returns authenticated remote pose with BigInt coordinates, age,
identity, diagnostics (no IPs); sendEvent(peerId, Uint8Array) returns queued,
not persisted. disconnect() stops networking; offline S1 need not load the
network codec or connect. HTTP discovery still limits x/z to +/-1e6m.
Game pose records are encoded/validated by A01 WASM; lab map mode is a
labeled isolated fixture adapter. A07 actual scene ABI and A01 S1 manifest
commitments must be supplied by composition, not fabricated here.

### TURN and Compose
See deploy/README.md for two isolated Rust containers and local coturn,
Linux host network with loopback-only binds. `python3 smoke.py --turn`
requires selected ICE candidate pairs of relay type at both ends, rather than
inferring TURN usage from the setting. Default smoke additionally rejects a
forged Ed25519 proof in a real browser context. Docker/Compose and new
browser scenarios are not executed in current environment. No physical
network partition, independent operators or public deploy claimed.

## Iteration 4 — browser crypto compatibility and E1 review

Actual job 142974926168 (cf5c0aa): strict Rustfmt, 8/8 Rust tests, native
build, strict Clippy and JS parse PASS; all three browsers fail at
SubtleCrypto.generateKey Ed25519 NotSupportedError.
Actual follow-up 142981095437 (bd0c426): same native checks PASS; Chromium
134.0.6998.35 and Playwright 1.51.0 fail explicit browser crypto preflight.
Chromium supports Ed25519 WebCrypto starting with version 137. A08 pins
Playwright 1.55.0 / Chromium 140 for supported-browser testing:
```sh
python3 -m pip install -r requirements-ci.txt
python3 -m playwright install --with-deps chromium
cargo build --locked
node e1-test.cjs
python3 smoke.py
```
No auth bypass or test skip. A11 must install this pin before running A08.
A09 also supplies actual Rust/WASM Ed25519 session proof operations:
publicKey(seed), signSessionProof(seed,188-byte proof), verifySessionProof.
A10 may inject its initialized A09 EventCodec as config.proofCodec; browser
uses it if native Ed25519 reports NotSupportedError. forceWasmProof is for
the staged verification. Seed is generated with CSPRNG, held in a JS
closure and zeroed on disconnect; not a nonextractable WebCrypto key.
Native keys stay nonextractable. No auth downgrade, no fallback on bad
signature. A09 WASM provider is currently C1 proof only; E1 receipt
signing requires supported native Ed25519 until reviewed A09 receipt API.

E1 exact 7b39438 approved for implementation by A00; public S1 capability
still zero, no production trust activation. Load web/e1.js before client.js
for explicit loopback-only review mode. Config reviewE1={storage,operatorGroups,
identity?,onReceipt?,onState?}, where operatorGroups is Map of pinned Ed25519
public-key hex to independent group identifier, identity is configured
nonextractable keypair, and storage implements A09 typed inventory(region,
cursor,snapshot), wants(region,entries), exactFrame(region,entry),
durableBatch(region,found). Typed inventory and batch evidence mapping are
documented in A09. A08 does not implement a second STSE codec or persistence.
Call syncRegionForReview(peerId,[rxBigInt,rzBigInt]) only on negotiated
peer. Receipts signed over exact E1 session context; request numbers,
round nonces, cursors, scope, lengths, batch digest, operator pins,
counters, backpressure, expiry and restart limits checked. Nonpersisted
evidence does not authorize removal; scan-complete is not applied or
replicated. No outbox deletion in A08. No production receipt issuer.
The review adapter requires actual A09 persistence; no fake storage.

Current staging pins A01 0445e34, A07 f8aee56, A09 dc2267a (see stage.py).
Stage builds actual A09 locked WASM separately and exposes it for forced
C1 proof test. It also builds native e1-storage local acceptance adapter
(no listener), calling A09 Replica::inventory/wants/exact_frame/durable_batch.
A09 currently pins an earlier A01 Git identity; bridge decodes the SAME
160-byte canonical manifest through A09 exported API and checks WorldId,
rather than casting distinct Rust types; root convergence remains required.
```sh
python3 integration/stage.py --a01 /path/a01 --a07 /path/a07 --a09 /path/a09 --out /tmp/a08-stage
node integration/e1-storage-test.cjs /tmp/a08-stage
python3 integration/browser.py /tmp/a08-stage
python3 integration/browser.py /tmp/a08-stage --a09-proof
```
E1 storage test pumps exact encoded E1 messages in a bounded ordered
in-process queue; calls real A09 native durable snapshot transactions,
checks signature/receipt, reload, exact signed frame and tamper/replay.
NOT actual WebRTC replication; staged browser tests separately exercise
real RTC signed STSE kind5 and both C1 proof providers across local partition.
E1 production activation/real RTC E1 durable replication/independent
operators remain blocked until actual acceptance. TURN only via separate
Compose gate, see deploy/README.md. No external service deployed.
Local V8 exact E1 codec checks: 31 assertions (all five max sizes, invalid
lengths/order/status, page continuation, replay/expiry). Independent Node22
WebCrypto test verified bilateral C1 and E1 receipt transcript, wrong key,
swapped nonce and tampered receipt status rejected. Committed Node test
with actual signatures, staged native/WASM/browser/Compose still requires
A11; local Cargo/Docker unavailable and Chromium loopback navigation
blocked by administrator. Do not equate baseline CI with scoped acceptance.
