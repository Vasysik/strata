# A08 local deployment candidate — not production

Linux Docker Engine with Compose v2 (not Windows/macOS).
Two Rust containers bind loopback using host networking. Coturn binds its
private internal bridge address 172.30.8.2, UDP 3478, relay ports 49160–49200.
No host port publication or external deployment; host Chromium routes directly
into the Docker bridge. Reserve 172.30.8.0/24 for this lab; do not run on a host
where that subnet overlaps an existing network. Only a trusted isolated host.
No allow-loopback-peers exception is needed. No public advertised address/NAT.
Secrets are ephemeral environment values, not committed. Container process/
inspect metadata is visible to local Docker administrators. No TLS/public
deployment or independent-host claim. Image tags are pinned. CI records actual pulls/builds; prior loopback-only
TURN run failed ICE gathering, current bridge candidate requires runtime proof.

From experiments/agent-08:

```sh
export WORLD_ID=921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e
export A08_FEDERATION_KEY="$(python3 -c 'import secrets;print(secrets.token_hex(32))')"
export TURN_USER=a08lab
export TURN_PASSWORD="$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
docker compose -f deploy/compose.yaml config --quiet
docker compose -f deploy/compose.yaml up --build -d
curl -f http://127.0.0.1:8081/health
curl -f http://127.0.0.1:8082/health
python3 smoke.py --turn
docker compose -f deploy/compose.yaml down
unset A08_FEDERATION_KEY TURN_PASSWORD
```

The test first requires actual UDP STUN Binding, then an authenticated
Chromium relay-only allocation with the exact advertised private address and
relay-port range. It records ICE candidate/error events and gathering state.
Each of the three authenticated clients must have two selected local AND
remote relay candidates, positive RTC sent/received bytes and actual pose
reception. It does not infer TURN usage from a checkbox. CI retains coturn
logs, container state, route and allocation evidence on failure, redacting
credentials. Local private lab addresses may appear in diagnostic artifacts.
No real separate NATs are simulated. For independent operators, a later
owner-approved production plan needs separately configured node identities,
TLS/WSS, authenticated federation and replay protection, exact origin allowlist,
public TURN relay address/ports with short-lived credentials, firewall policies,
secret rotation and disk quotas. Current loopback parser/shared secret cannot
be promoted unchanged. No public deploy performed.

## Coturn startup regression (iteration 7)

Exact eeb9f8f run 46752222631, job 143020368230, artifact 15544745595
(SHA256 a8776083d8e7f07b2abb954ea9b575822c1c3201e50b9e6ed7076a857ddca5ce):
container Exited (126), entrypoint failed executing /usr/bin/turnserver with
Operation not permitted. This occurred before ICE. The upstream image applies
cap_net_bind_service=ep to turnserver; dropping all bounding capabilities can
make execve return EPERM even on an unprivileged listening port. Restore only
NET_BIND_SERVICE for coturn, not for Rust nodes. Keep cap_drop ALL and
no-new-privileges, no privileged mode or public ports. CI records actual
image file capabilities and process capability masks, redacted effective config,
container state and logs even when stopped, before cleanup. UDP Binding is
mandatory readiness; authenticated Allocate and actual relay-only traffic
remain mandatory. No change to protocol, A09 pin, or public E1 policy.
