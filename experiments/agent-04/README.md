# A04 historical simulation

PR #13 / issue #2. Iteration 2, experimental S1 integration. P3-01..04, P3-05..12, P3-14..18 partial. No production task closed.

## Actual procedural S1 path (primary)

From a Git checkout of this repository, with Rust stable (including rustfmt/clippy), Python 3 and Git:

    bash experiments/agent-04/s1/build.sh /tmp/a04-s1
    python3 -m http.server 8080 --directory /tmp/a04-s1

Open http://localhost:8080. Or open the generated index.html directly; graph embedded inline. The separate history.json is the same Rust output. No network required to view. Build fetches only exact public Git objects from this repository's origin if absent. For reproducible evidence, ensure origin is Vasysik/strata. No repository branch checkout or modification; git archive extracts immutable sources into a temporary directory, builds actual A03/A01 libraries with their own committed locks, links A04 bridge against them and runs Rust test and Python invariant validation. No copied terrain/ID algorithm or second lockfile. The default development seed is 42, optional second argument changes it; if no viable cross-zero pair exists, fail explicitly instead of inventing terrain. A01 pinned 454139482bb88f7c4cc1cd3904351b191cbd9ea2, A03 pinned b52469cf8f9b8319a07727371f3ce95c3a3ce28e. A03's old CI actually compiled and passed five tests, but lint failed; A01 C1 exact SHA parity pending. These are development dependency snapshots, not accepted production contracts.

The generated static Pages payload consists of index.html and history.json. A11/HQ #25 own publishing; suggested path agents/a04/ only after checks succeed. No workflow or Pages configuration changed by A04. For browser evidence, install Playwright Chromium and Firefox in CI, then:

    python3 experiments/agent-04/s1/browser_smoke.py /tmp/a04-s1

This uses the actual generated graph, switches eras and regions, selects a panel parcel, follows it into decline, checks JS errors and saves six genuine screenshots in screenshots/. No screenshot exists until execution. Check strict formatting of the S1 bridge separately: rustfmt --edition 2021 --check experiments/agent-04/s1/main.rs. Run clippy-driver using the same Rust library arguments as build.sh (with -D warnings); do not suppress lint failures. S1 code not yet verified.

## Semantic handoff

A03 samples at 250m spacing from two actual adjacent macros crossing x=0, choose first connected region pair by deterministic candidate ordering; only use shared seam when both samples allow passage, natural heights must match. Macro hydrology is provisional, coarse route/foundation access not proof at 10m tile scale. Negative x and cm anchor via A01. Actual C1 ObjectKey/WorldId/EdgeId constructors, not local numeric/hash emulation. The dev manifest commits a version string and explicit parameters; production artifact/parameter digest and A03 full WorldManifest-keyed generator/typed TerrainQuery still pending. Route ties use stable lattice coordinates, not yet C1 canonical node-ID ties; no claim of canonical type-2/3 record bytes. JSON is a producer exchange format with logical C1 fields, not wire/record codec.

Epoch 0 nature, 1 settlement, 2 industry and road, 3 rail and panel housing, 4 urban expansion, 5 selective reconstruction, 6 maintenance shock and abandonment. Calendar proxy years 0/20/45/70/95/120/155. The original population model was fixture-only; now regional finite mineral deposits, extracted/consumed ore, one shared edge shipment, jobs bounded by residents, housing/demand, signed net migration and available land. West panel may be replaced by a megastructure; east retains S1 panel typology. All parcels born at a genuine suitable dry A03 sample and assigned an adjacent reserved trunk or settlement access node. 24m x 24m footprints, explicit boundary entrance and local route ID/anchor, grade delta capped +/-100 cm (not a validated cut/fill engineering plan). No terrain mutation, no interpolated fine-scale grade until A03 agrees. Coarse road route is a 250m cell corridor; no bridge/tunnel if water or steep slopes block it. Housing/ore are abstract proxy units. External maintenance shock is explicit development scenario, not inferred resource depletion. Region pair selected together; reverse region application gives equal serialized graph; not proof of arbitrary global generation order.

A05: epochs[epoch].parcels where c1_typology==1; footprint=[min,max] global (x,y,z) i64 cm, entrance global, stable id/history/road hex strings, birth_epoch ordinal, grade_delta_cm and maintenance 0..1000. road_anchor gives the coarse access node; local access line is a proposal, not proof of collision-safe route. Footprint 24m square accommodates one small A05 section; larger footprints require coordination. Cottages/factory/megastructure have c1_typology null until registry approved. A06: age_years from last construction/replacement, maintenance and abandonment_permille (0/1000); natural moisture and exposure are A03/A06 responsibility. A10: events sorted (epoch,stage,id), global anchor, kind/cause registry, predecessor list, subject, optional parcel. Events in both regions included in one graph with region key; shared route references can be cross-region. UI selects the actual graph rather than fabricating historical evidence. Nature array [x lattice,z lattice,natural_cm,passable,suitability,minerals].

## Regression fixture (NOT S1)

The old manually authored 15x9 map is retained in the original fixture package solely for seven existing regression checks and compatibility with A11 snapshot commands. It is not the S1 input, not a nature generator, and must not be published as S1:

    cargo fmt --manifest-path experiments/agent-04/Cargo.toml -- --check
    cargo clippy --locked --manifest-path experiments/agent-04/Cargo.toml --all-targets -- -D warnings
    cargo test --locked --manifest-path experiments/agent-04/Cargo.toml
    cargo run --locked --manifest-path experiments/agent-04/Cargo.toml -- json
    cargo run --locked --manifest-path experiments/agent-04/Cargo.toml -- atlas

Historical evidence: https://github.com/Vasysik/strata/actions/runs/46730327371/job/142939595297, original SHA ccb8ffa5f021a6d82226cf12fa5c37c69d3598a0: 7/7 Rust tests passed, native build passed, JSON and HTML generated. rustfmt failed; clippy possible_missing_else on adjacent guards. Applied the exact rustfmt output from the CI diff (five checked hunks), separating the guard clauses. New strict CI not yet verified. Local cargo, rustc, rustfmt unavailable; direct GitHub DNS unavailable; only GitHub writes and historical CI confirmed. S1 tests, atlas build/browser, and new lint results pending A11. No fabricated outputs. No main, workflow or other agent branch changes. Rollback: revert only A04 iteration commits. Next: A11 pin updated SHA, run S1 build and tests, provide lint diagnostics, then integrate A03 C1 TerrainQuery / actual 10m grade, A05 real panel building, A06 actual material age, A10 real history discovery.
