> **Iteration 2 update:** [VERTICAL_SLICE.md](VERTICAL_SLICE.md) specifies C1 interface ownership and consumer reviews; root restrictions remain unchanged.

# A00 — ownership ledger (proposal C0)
Base: 02e31188172d7fb1af539fd6bc54946d884bf319; issue #3. This is a coordination proposal, not a transfer of an agent's assigned scope or an accepted change to AGENTS.md.
Confirmed by the owner prompt: A00 coordination/ADRs, A01 workspace, A11 CI. A01 issue #1 and A04 issue #2 confirm their stated experimental scopes; A03 terrain is referenced by #2. Other rows are suggested responsibility boundaries and must be reconciled with each agent's actual prompt/issue before any production write. An existing explicit assignment overrides a suggested row. No agent may acquire another's paths by citing this document.

| Agent | Candidate production boundary (not yet allocated by this document) | Backlog focus | Consumes / provides |
|---|---|---|---|
| A00 | docs/coordination/, ADRs, integration and root change proposals | P0-12; coordinates P0-01..12 | all interfaces / decisions and acceptance |
| A01 | root Cargo workspace/toolchain; core/math/world contracts with reviewers | P0-02,05..08; P1-02 parity spike (#1) | manifest, IDs, fixed-point, vectors |
| A02 | render and WASM mesh adapter (proposed) | P1-01..12,16 | semantic plans / MeshBatch, capability evidence |
| A03 | terrain/hydrology (referenced in #2) | P2-01..14 | A01 / TerrainQuery, shared edges |
| A04 | history/urban (#2) | P3-01..18 | A01,A03 / HistoryGraph, parcels, grade changes |
| A05 | architecture/interiors (proposed) | P4-01..20 | A03,A04 / BuildingPlan, portals, colliders |
| A06 | decay/material/atmosphere/audio (proposed) | P5-01..13 | A02,A03,A04,A05 / semantic damage and cosmetic art |
| A07 | physics/controller (proposed; coordinate A02/A10) | P1-13..15 | A03,A05 / CollisionShape, EntityPose |
| A08 | protocol/network/node (proposed) | P0-11,P6 | A01,A07,A09 / frame/transport, AOI, node |
| A09 | storage/persistence (proposed) | P7 | A01,A08 / SignedEvent, convergence, replica status |
| A10 | gameplay/web integration (proposed) | P8; P1-02,15 coordination | A02,A07,A08,A09 / playable browser journey |
| A11 | CI/test gates and benchmark evidence | P0-01,03,04,08..10 coordination; P9 verification | all / real CI, artifacts, matrix |

P0-08 is a shared acceptance gate: A01 supplies vectors, A11 executes them, A00 checks evidence. P0-09/10 are cross-cutting: A11 owns harness/CI, component owners instrument their own code; allocation needs confirmation. P9 belongs to all component owners; A11 owns verification, owner approves release. No task is marked done here.

## Reservation protocol
1. Search current open PRs/issues/branches; claim an issue with agent ID, exact files, base SHA, backlog, dependencies and proposed acceptance. Do not start a second PR for same scope.
2. Until shared types/workspace are accepted, each agent writes only experiments/agent-NN/ with its own Cargo.toml [workspace], lock, fixtures, README. A00 writes coordination docs and its own oracle. No edits to prototype/root or another agent's files.
3. Shared path changes are separate, explicitly agreed PRs. A01 owns workspace and canonical implementation, A11 owns workflow files. A00 proposes root roadmap/backlog/AGENTS changes, not silent edits; owner approval required for world/trust/art/license/deploy decisions.
4. Interface producer + consumer reviewers must agree exact schema and evidence. A00 records disagreements and proposes resolution; owner authorizes merge. No agent forces another branch or merges main.
5. Every PR: linked issue, base/head SHA, scope, commands/results, dependencies, risks, compatibility, rollback, next step. Draft if unverified. Keep acceptance checkboxes open until accepted and merged.
