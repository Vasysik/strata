# A04 historical simulation

PR #13 / issue #2. Iteration 3: workspace port and common S1 integration candidate. Not production acceptance.

## Source and build

The actual six-epoch simulation is now in `crates/strata-history`, depending on A01's shared workspace core/math/world. The old 15x9 fixture remains only for legacy regression. `experiments/agent-04/s1/main.rs` is the integration harness, not a second simulation. A01 owns root Cargo membership and Cargo.lock; A04 has not edited them. A03's producer adapter at `experiments/agent-03/integration/lib.rs` supplies the basin, typed queries, grade application and tile production. Use Rust 1.85.1, committed dependencies and --locked.

Prerequisites: an A00-reviewed assembled Git checkout containing all four actual semantic role crates, root membership/lock, A03 adapter and A04 harness, the exact S1 parameters and reviewed source list. Generate the one shared manifest with A01's CLI in that checkout (OUTPUT must be absent; no invented fallback):

    cargo +1.85.1 run --locked -p strata-world --bin s1_manifest -- build "$ASSEMBLED" "$LIST" "$MANIFEST_DIR"
    bash experiments/agent-04/s1/build.sh "$OUTPUT" "$MANIFEST_DIR" "$ASSEMBLED" "$LIST"
    python3 experiments/agent-04/s1/browser_smoke.py "$OUTPUT"
    python3 -m http.server 8080 --directory "$OUTPUT"

The harness verifies the manifest against exact committed sources/parameters with A01, consumes its 160 bytes, generates the same world twice and compares outputs byte-for-byte, verifies record hashes/invariants and gates publication on strict Rust checks. The browser test requires installed Playwright Chromium and Firefox. A11/HQ #25 own publishing; never publish the old fixture as S1. No workflow changed here.

## Semantic contract and handoff

Reference regions (-1,0) and (0,0), 250m coarse settlement/transport lattice and shared A03 basin. Epoch 0 nature, 1 settlement, 2 industry and road, 3 rail and panel housing, 4 urban expansion, 5 selective reconstruction, 6 maintenance shock and abandonment. Exact epoch labels and years must match the common parameter file. Population, jobs, housing, finite deposits, ore and migration are bounded simulation quantities, not physical measurements.

Settlement parent RegionId; local route and parcel parent SettlementId slot 0; trunk road/rail parent shared EdgeId, western lexicographic anchor, slots 0/1. Dijkstra ties use canonical ChunkId of the unique coarse sample. HistoryEvent key uses subject parent, slot kind<<32 | 0 and stable anchor. Causal stage order settlement 3, trunk 4, local street 5, allocation 6, construction/renovation/decay 7. Predecessors must precede the event by epoch/stage and IDs are recomputed by the shared core.

Select the lowest valid final panel-nine ParcelId after A03 natural and engineered queries. Approach samples at 1m, slope <=120 permille, exact engineered query entrance height and <=5 cm discrepancy against mesh triangle. Actual road approach, entrance, pad samples and natural/engineered tile data exported; no synthetic fallback. A05 must still prove continuous capsule traversal and foundation/excavation; constant rectangular delta is not a flat foundation plan.

Output contract (only after successful execution):
- manifest.bin: exact A01 160-byte manifest; generator.txt and params.txt preserved from the verified package.
- history.json: graph, epochs, world, selected_parcel and selected_history.
- handoff.json: matching parcel, entrance, road approach, grade patches and tile samples.
- records.json: index and hashes of C1 type-2 history graphs, type-3 selected panel, type-10 tiles, and 72-byte local GradeOverlay bodies (not new network tag).
- history-*.bin, selected-parcel.bin, grade-*.bin, tile-*.bin: shared codec bytes. Region history includes explicit external_event_ids ancestor closure pending A00 ownership-policy review; no fabricated predecessors.
- index.html: seven timeline positions (nature + six historical epochs), actual selected panel and full predecessor closure. No separate world generated in JavaScript.

A05/A06/A10 must consume the exact same manifest.bin and selected_parcel/selected_history. Do not select an independent parcel or calculate a replacement WorldId. A06 uses age_years, maintenance and abandonment; A10 uses actual ordered causal event records. Experimental non-panel typologies are not claimed as accepted C1 type-3 records.

## Evidence and limitations

A11 old isolated fixture strict CI succeeded at dcb8c2a08289805875a0f0131e9cf6a658ee9c76: https://github.com/Vasysik/strata/actions/runs/46734094619/job/142953314516 (7 tests, fmt, clippy, native/JSON/browser). That run is not S1 evidence. This port and the new S1 integration test have not been compiled or run locally: cargo/rustc/rustfmt unavailable, direct GitHub DNS unavailable. Common manifest must be generated from the complete reviewed assembly; root workspace integration/lock belongs to A01. Actual WorldId, selected ParcelId, binary artifacts, browser screenshots and S1 strict CI are not available yet. No invented bytes, screenshots or claims of successful S1. Rollback: revert A04 iteration commits only.

Legacy regression only:

    cargo fmt --manifest-path experiments/agent-04/Cargo.toml -- --check
    cargo clippy --locked --manifest-path experiments/agent-04/Cargo.toml --all-targets -- -D warnings
    cargo test --locked --manifest-path experiments/agent-04/Cargo.toml
