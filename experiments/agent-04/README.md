# A04 regional history fixture

Experimental only, P3-01/02/03/04/06/07/08/09/10/11/12/14/15/16/18 (partial coverage; no acceptance closure). No dependencies or external assets. Source written for this repository; root license remains owner decision.

## Reproduce

From repository root, with Rust stable installed:

    cargo test --locked --manifest-path experiments/agent-04/Cargo.toml
    cargo run --locked --manifest-path experiments/agent-04/Cargo.toml -- json > /tmp/strata-a04.json
    cargo run --locked --manifest-path experiments/agent-04/Cargo.toml -- atlas > /tmp/strata-a04.html
    python3 -m json.tool /tmp/strata-a04.json > /dev/null

Open /tmp/strata-a04.html locally. Six maps and three causal histories are produced by the same Rust graph; no prerecorded demonstration. For formatting use cargo fmt --manifest-path experiments/agent-04/Cargo.toml and review diff before committing. Local environment had neither cargo nor rustc; commands and lockfile compatibility are unverified, not CI results.

## Candidate fields for A05, A06, A10

Schema a04-fixture-v1, row-major cell indices (x = cell % width, y = cell / width), zero-based era, region-local IDs only. Road IDs and event IDs use disjoint namespaces conceptually; events carry footprint cell, previous event ID (null on creation), cause, land use, typology, road connection (local spur ends at parcel entrance, not a road through building geometry), grade delta in fixture height units and decay signal 0..100. Roads have kind, ordered cells, opening era. Bridge/ford designation implicit in fixture '+' only. Natural elevations never modified. Snapshot tracks population, jobs, capacity, migration, maintenance, freight, land and remaining resource. The three settlement locations are selected by suitability in non-overlapping bands; road/rail corridors reserved before local frontage; integer Dijkstra, deterministic ties, diagonal corner checks. Factory creation tied to finite extraction, housing to target demand, selected panel lots replaced, old fabric retained, decline recorded as successor events.

## Limits / integration

Fixed 15x9 authored terrain test map and six fixed epochs, not a nature generator or regional exchange model. Each band has a finite initial resource budget, no geology mass balancing or inter-region flows. Maintenance, jobs, decay and reconstruction rules are deliberately simplified. Rail and road may share a corridor; no grade separation, bridge dimensions or engineering validation; local frontage is one cell and zoning is limited to one-cell lots. No utilities, full urban morphology, global IDs, canonical byte/hash encoding, chunk borders, seeded variations, geometry or material generation. Grade delta is an instruction candidate only. No WASM or browser tests run. Tests are authored, not executed; no screenshots or measured output yet.

A01/A03/A00: replace fixture coordinate/ID conventions with accepted canonical types and actual TerrainQuery before production port. A05/A06/A10: review event/road/decay fields before coupling. A11: add isolated cargo test, fmt and JSON/atlas reproduction in CI; retain generated outputs as artifacts. Next: fix any CI failures, then separate cross-region flows and parcel/road reservations with actual terrain contract. Rollback: discard this isolated branch; no production files changed.
