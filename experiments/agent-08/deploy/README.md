# A08 local deployment candidate — not production

Linux Docker Engine with Compose v2; host network namespace (not Windows/macOS).
Two Rust containers, two ports, one coturn container, all loopback-bound.
Only run on a trusted isolated test host. The allow-loopback-peers TURN option
is intentional for this lab, NEVER use it on an Internet-facing TURN server.
Secrets are ephemeral environment values, not committed. Container process/
inspect metadata is visible to local Docker administrators. No TLS/public
deployment or independent-host claim. Image tags are pinned but digests and
actual pulls/builds require A11 verification; not yet run by A08.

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

The relay-only test uses actual browser ICE stats; each selected local AND
remote candidate must be relay. It does not infer TURN usage from a checkbox.
No real separate NATs are simulated. For independent operators, a later
owner-approved production plan needs separately configured node identities,
TLS/WSS, authenticated federation and replay protection, exact origin allowlist,
public TURN relay address/ports with short-lived credentials, firewall policies,
secret rotation and disk quotas. Current loopback parser/shared secret cannot
be promoted unchanged. No public deploy performed.
