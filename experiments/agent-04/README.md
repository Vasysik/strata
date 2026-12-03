# A04 historical simulation

PR #13 / issue #2. Iteration 4: feature freeze, fixed-pair search and S1 integration repair. Not production acceptance.

## Source and build

The actual six-epoch simulation is now in `crates/strata-history`, depending on A01's shared workspace core/math/world. The old 15x9 fixture remains only for legacy regression. `experiments/agent-04/s1/main.rs` is the integration harness, not a second simulation. A01 owns root Cargo membership and Cargo.lock; A04 has not edited them. A03's actual root `crates/strata-terrain` supplies the basin, typed queries, grade application and tile production. Use Rust 1.85.1, committed dependencies and --locked.

Prerequisites: an A00-reviewed assembled Git checkout containing all four actual semantic role crates, root membership/lock, actual A03 root crate and A04 harness, the exact S1 parameters and reviewed source list. Generate the one shared manifest with A01's CLI in that checkout (OUTPUT must be absent; no invented fallback):

    cargo +1.85.1 run --locked --manifest-path "$ASSEMBLED/Cargo.toml" -p strata-world --bin s1_manifest -- build "$ASSEMBLED" "$LIST" "$MANIFEST_DIR"
    bash experiments/agent-04/s1/build.sh "$OUTPUT" "$MANIFEST_DIR" "$ASSEMBLED" "$LIST"
    python3 experiments/agent-04/s1/browser_smoke.py "$OUTPUT"
    python3 -m http.server 8080 --directory "$OUTPUT"

The harness consumes only A01's canonical package filenames (generator.txt, params.txt, manifest.bin, world-id.txt, build.json, SHA256SUMS); the long S1-PARAMS-v1.txt name identifies source input, not package output. It verifies against exact committed sources with A01, executes A03 natural diagnostic example, compares A04 selection trace to the actual A03 records, generates the same world twice and compares outputs byte-for-byte, verifies record hashes/invariants and gates publication on strict Rust checks and real browser smoke. The browser test requires installed Playwright Chromium and Firefox. Failed runs leave diagnostic logs, not partial publishable history artifacts. A11/HQ #25 own publishing; never publish the old fixture as S1. No workflow changed here.

## Semantic contract and handoff

Reference regions (-1,0) and (0,0), 250m coarse settlement/transport lattice and shared A03 basin. Epoch 0 nature, 1 settlement, 2 industry and road, 3 rail and panel housing, 4 urban expansion, 5 selective reconstruction, 6 maintenance shock and abandonment. Exact epoch labels and years must match the common parameter file. Population, jobs, housing, finite deposits, ore and migration are bounded simulation quantities, not physical measurements.

Settlement parent RegionId; local route and parcel parent SettlementId slot 0; trunk road/rail parent shared EdgeId, western lexicographic anchor, slots 0/1. Dijkstra ties use canonical ChunkId of the unique coarse sample. HistoryEvent key uses subject parent, slot kind<<32 | 0 and stable anchor. Causal stage order settlement 3, trunk 4, local street 5, allocation 6, construction/renovation/decay 7. Predecessors must precede the event by epoch/stage and IDs are recomputed by the shared core.

Select the first viable settlement pair ordered by suitability then canonical node ID within the two fixed regions. No top-12 truncation or arbitrary four-frontage gate; require actual two settlements, epoch-3 panel, surviving final panel and valid access before accepting a pair. Select lowest valid final panel-nine ParcelId in that history. Approach samples at <=1m, slope <=120 permille, actual A03 mesh_surface_y; planned entrance = center natural_y + grade delta, within 5cm of exact mesh. Solve every integer grade delta in the original +/-100cm cap in order 0,-1,+1,...,-100,+100 until feasible. Actual road approach, entrance, pad samples and natural/engineered tile data exported; no synthetic fallback. A05 must still prove continuous capsule traversal and foundation/excavation; constant rectangular delta is not a flat foundation plan.

Output contract (only after successful execution):
- manifest.bin: exact A01 160-byte manifest; generator.txt and params.txt preserved from the verified package.
- history.json: graph, epochs, world, selected_parcel and selected_history.
- handoff.json: matching parcel, entrance, road approach, grade patches and tile samples.
- records.json: index and hashes of C1 type-2 history graphs, type-3 selected panel, type-10 tiles, and 72-byte local GradeOverlay bodies (not new network tag).
- selected-terrain-query.bin: exact type-1 natural query at selected parcel center in epoch 6, for A06.
- history-*.bin, selected-parcel.bin, grade-*.bin, tile-*.bin: shared codec bytes. Region history includes explicit external_event_ids ancestor closure pending A00 ownership-policy review; no fabricated predecessors.
- index.html: seven timeline positions (nature + six historical epochs), actual selected panel and full predecessor closure. No separate world generated in JavaScript.

A05/A06/A10 must consume the exact same manifest.bin and selected_parcel/selected_history. Do not select an independent parcel or calculate a replacement WorldId. A06 uses age_years, maintenance and abandonment; A10 uses actual ordered causal event records. Experimental non-panel typologies are not claimed as accepted C1 type-3 records.

## Evidence and limitations

A11 old isolated fixture strict CI succeeded at dcb8c2a08289805875a0f0131e9cf6a658ee9c76: https://github.com/Vasysik/strata/actions/runs/46734094619/job/142953314516 (7 tests, fmt, clippy, native/JSON/browser). That run is not S1 evidence. This port and the new S1 integration test have not been compiled or run locally: cargo/rustc/rustfmt unavailable, direct GitHub DNS unavailable. Common manifest must be generated from the complete reviewed assembly; root workspace integration/lock belongs to A01. Actual WorldId, selected ParcelId, binary artifacts, browser screenshots and S1 strict CI are not available yet. No invented bytes, screenshots or claims of successful S1. Rollback: revert A04 iteration commits only.

Legacy regression only:

    cargo fmt --manifest-path experiments/agent-04/Cargo.toml -- --check
    cargo clippy --locked --manifest-path experiments/agent-04/Cargo.toml --all-targets -- -D warnings
    cargo test --locked --manifest-path experiments/agent-04/Cargo.toml

## Iteration 4 evidence and rejection diagnosis

- Exact isolated CI at eb853ceb5e6af4ace88e9dc839d79583f2a05b49: 7/7 legacy tests, fmt/clippy/browser pass, https://github.com/Vasysik/strata/actions/runs/46739315831/job/142974926111 . Not root S1.
- Run 46738207301 previously compiled legacy S1 harness but failed fixed-pair generation. Run 46739315832 blocked by 13 reviewed-source mismatches and manifest CLI. Latest inspected run 46741907843 artifact 15538907031 actually downloaded: history-crate.log says package ID strata-history did not match; nature-lib.log says missing crates/strata-terrain/src/nature.rs. Core locked/fmt/clippy green; 69 source-review mismatches and missing staged semantic roles. This is staging, not proof of algorithm rejection on new head. No official new WorldId/selected parcel exists yet.
- New diagnostics: A04_CELL (all 512 actual cells, y/slope/flood/suitability/resource proxy and first exclusion), A04_EDGE (976 actual coarse edges and rise constraints), A04_REGION (counts/deposits), A04_REACH (Dijkstra reachable nodes), A04_PAIR (road, rail, settlement frontage, real history rejection), A04_PARCEL (grade/approach rejection or allocation), A04_FINAL_PARCEL and A04_SUMMARY. report_selection.py cross-checks A03 actual cells.csv/diagnostics.json/manifest.bin, region counts and seam edges. Preserve complete failure trace. No numerical counts invented when CI is blocked.
- Same thresholds: slope 160 permille for coarse land, risk <800, settlement suitability >100; road rise <=3500cm and rail rise <=1500cm per 250m edge; natural/mesh approach slope <=120 permille; grade +/-100cm, footprint half-size 1200cm, pad samples +/-1100cm and <=100cm relief from planned entrance. No seed change, no road excavation outside parcel, no artificial building. Coarse road remains planning graph, A05/A07 prove actual movement/foundation later. Search changes alter generator commitment; do not reuse old WorldId.
- A01 owns membership/lock; A11 must stage actual crates/strata-terrain and crates/strata-history plus architecture/decay, actual root Cargo.lock, reviewed full source list. A04 semantic inputs: crates/strata-history/Cargo.toml, crates/strata-history/src/lib.rs, experiments/agent-04/s1/main.rs. Build and verification scripts are included in review inventory; no second manifest. A04 does not edit root/shared workflows. New Rust code requires real exact-head build, fmt, clippy, tests and browser evidence. No freeze/merge or downstream artifact delivery until green.
