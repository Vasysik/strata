> **Archived C0 fixture:** do not use for C1 or production compatibility. C1 golden vectors and actual canonical implementation are owned by A01/A09, verified by A11.

# A00 C0 conformance fixture (experimental)

Run from repository root: `python3 experiments/agent-00/conformance.py -v`.
Stdlib only; no dependencies, network, Rust workspace or external service. Local A00 execution: 5 tests passed (including 10,000 seeded coordinate cases). Manifest is 136 bytes; frame header 84 bytes. World digest golden: `96a1f5d290a7b2ae4d3fc5e6686a6f7d41ccf6fc70813257f9aceee156984768`.
To reproduce the manifest digest from this directory: `python3 -c 'import conformance as c; print(c.world_id(c.manifest()).hex())'`.

Tests cover identity, malformed genesis, negative/boundary coordinates, grid reconstruction and nesting, exploration order independent ID derivation, symmetric edge hash and malformed/wrong-world frames. The edge helper hashes an already validated pair; it does not validate spatial adjacency. Frame payload is opaque and sender is unauthenticated. No production networking, signature, terrain/history or geometry implementation. No cross-platform Rust/WASM evidence; A01 owns canonical implementation and A11 must run parity CI. Candidate only, see docs/coordination/CONTRACTS.md. Delete this fixture or update it after agreed contract freeze; never use it as competing engine.
