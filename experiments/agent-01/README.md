# A01 C1 integration candidate

P0-02/05/06/07/08, P1-02 parity spike; draft, gates open. Canonical code moved (not duplicated) to root Cargo workspace: strata-core (160-byte manifest, WorldId, commitments), strata-math (coordinates, grid size, floor and unbiased bounded arithmetic), strata-world (grid/edge/object IDs, stage registry, fixture), strata-web (actual WASM ABI). Legacy prototype remains independent, excluded from workspace. Exact A00 C1 identity contract: https://github.com/Vasysik/strata/blob/79491a9b46481f95a2357a8bc7c33162e0280845/docs/coordination/C1.md . Old experimental encodings rejected. No release or merge.

## Interfaces for other agents
See crates/strata-world/README.md. All semantic integers are LE and cm, no float in canonical generation. Geometry/event/transport producers own their algorithms. Parent lineage/root validity, duplicate semantic slots, typed artifact/parameter document schema and owner approval remain outstanding.

## Verification from repository root
    bash experiments/agent-01/scripts/check.sh
    bash crates/strata-web/build-pages.sh target/pages/c1
    python3 -m http.server 8080 --directory target/pages/c1

Node runs actual WASM exports and exact byte comparison. Browser page at / is a diagnostic only, never gameplay. Build uses relative assets; HQ #25 can stage this directory beneath the reviewed site without deploying unreviewed code. A11 should test Chromium and Firefox actual load and status[data-result=pass], capture screenshots and negative mismatch. No workflows or Pages settings changed by A01.

Rust toolchain 1.85.1 pinned. Root lock retains all actual Cargo-resolved registry package records/checksums from A11 artifact 15530524696; local workspace records updated for crate move, require actual Cargo --locked check on new root graph. A11 must regenerate if Cargo rejects the lock and return generated artifact; do not silently update it in normal CI. No local Rust toolchain available. Historical 80-byte results are not C1 evidence. C1 original 3190-byte fixture passed actual native x86_64/aarch64 and WASM parity on 4541394, run 46733416611 (6 tests per architecture, strict Clippy PASS, fmt FAIL). Extended vectors add a custom L/V manifest, clipped macro cells, region/macro edges, nonzero-y parent chain and a forced rejection with accepted draw index. New root-SHA CI is required; earlier C1 proof does not cover the port or extended vectors.

No production task closed. Revert port commit to roll back; no deployed world or data migration. Do not edit prototype behavior or other agents' files.
