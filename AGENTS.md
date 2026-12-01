# STRATA development contract

Work only in this repository. Never modify other repos or production services. Preserve playable prototype until replacement works. ROADMAP, docs/ARCHITECTURE and docs/BACKLOG are baseline; changes to world identity, trust model, art direction, licensing or production deployment require explicit owner approval.

Every iteration:
1. Read main, open PRs, backlog dependencies, CI. Pick highest-priority unblocked incomplete task; avoid overlap.
2. Branch work/<task-id>-<short-name> from current main. One coherent feature/vertical slice per PR.
3. Implement actual behavior, not placeholders. Add tests for normal, edge and adversarial cases, fixtures/metrics as relevant. Keep browser demo working. No mock success, disabled tests or fake FPS.
4. Run checks; report exact commands/observed results. Missing tooling -> CI; never claim success before verification. Screenshots/video for visible changes, profiling data for optimization, protocol compatibility evidence for networking.
5. PR includes IDs, rationale, risk, test evidence, rollback/migration and limitations. Never push to main or merge without owner approval or explicit approved policy. Mark done only after acceptance passes and merge.
6. Update backlog status/changelog in PR; leave specific next action. Review failed CI first.

Invariants: canonical world identity/version, fixed-point deterministic authoritative generation, chunk order independence, stable IDs, no unbounded all-to-all mesh, no mandatory single node, bounded parsers, signed persistent ops, replay protection. Render-only floats allowed. No hidden central server. No secret/IP telemetry without consent. Lock dependencies and record asset provenance.

Done = actual implementation + tests + documentation + reproducible CI + acceptance evidence + review. Never rewrite released world history without explicit migration and approval.
