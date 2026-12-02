# STRATA development-only lived site history

Run this stage on the original Actions ZIP **15641783493**, the audited Western `lot-assignments.tsv`, and `tools/metro/agc2-ensemble-source-index.json` (SHA-256 `188ddfbb…65d3`):

```sh
python3 tools/metro/export_dev_site_lifecycle.py ACTUAL47.zip lot-assignments.tsv tools/metro/agc2-ensemble-source-index.json
python3 tools/metro/export_dev_site_lifecycle.py ACTUAL47.zip lot-assignments.tsv tools/metro/agc2-ensemble-source-index.json --parcel 6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f
python3 tools/metro/test_dev_site_lifecycle.py ACTUAL47.zip lot-assignments.tsv tools/metro/agc2-ensemble-source-index.json
```

The Python entry point `build_sources(zip_bytes, tsv_bytes, index_bytes).load(parcel_id)` validates input hashes and all 458 original assignment receipts, then produces a content-addressed history overlay only for the requested parcel. It binds to the established 37-site western cohort. Results do not depend on how sites are explored or the cache state. Chronological event parents include meaningful cross-parcel dependencies and must exist and precede the child. `discoverable_traces[]` holds a stable ID, source event ID, Russian display text and semantically named room role. Local events are listed by ID; dependencies may include genuine other parcels. Epoch is a source model tick, not an inferred calendar year.

## What is source-backed and what is modeled

- Only lot assignment, capacity pressure, street attachment, district frames and economic data are observed planning facts in these inputs. Model outputs (construction, occupancy, partial vacancy, workshop closure, reduced service, civil preparedness) are labelled `fictional_dev_simulation`, with no claim that A04 already simulated these events. No individual residents have been simulated.
- The extraction-job collapse (16,920 to 3,760 raw model units) and depletion of modeled ore supply trigger default epoch-6 change; the source housed count remains 6,516. The seed can select which addresses show modeled losses without asserting the whole district emptied.
- Period framing is fictional Cold-War-inspired civilian preparedness. A meeting notice is not evidence that a shelter, military asset or underground network exists.
- In the 8-storey example, the ledger marks move-in; sustained shortage creates a footprint/capacity review. The traced workshop connection is a utility survey (no verified heat plant or built conduit). Its endpoints bind to actual parcels, but independent geometry, passage, hydraulic and structural checks are prerequisites. Nothing here changes original 004, official history, geometry, or physics.

The default exact cohort currently yields 238 unique events, 164 event-bound traces and 66 engineering reviews. Cohort digest `114778748eb21bf3bad0fa9c8b278f1b24787620a92962a3fd98e3173c7ce482`.

## First physical location binding

Take the actual canonical tower parcel body (SHA-256 `2c61c0e0…7f14`) from the established ensemble source. If deriving it with the original exporter, remove only its shell-output LF. Run:

```sh
python3 tools/metro/bind_dev_landing_trace.py ACTUAL47.zip lot-assignments.tsv tools/metro/agc2-ensemble-source-index.json heavy.json
```

This binds the **key ledger** to the existing stepped tower's actual independently walked ground landing, not to an approximate lot centre. The standing volume has unique floor-slab support and exact horizontal/vertical clearance against the 303 source solids. It is an observation proximity anchor. A10 must use it only if the matching parcel bytes are presently admitted by both rendering and controller, and an actual browser route triggers it without camera/pose injection. There is no decorative mesh or accepted UI supplied by this stage. Never silently relocate to a different source or altered layout; update the pin and repeat the proof when interiors change.

If using the apartment producer at `ea45c8a6` and its original cohort index `954d2031…`, supply its exact canonical overlay (SHA-256 `be5a91ff…ad08b2`, no final LF) as `--apartment-overlay apartments.json` to the binder. This also verifies matching structure and assignment, the actual `floor-0-common-landing` room ID, and the same standing clearance against static interior solids and both positions of every door leaf. This does not open a door or attest a browser input path. The default binder is unchanged. For regressions run `python3 tools/metro/test_dev_landing_trace.py ACTUAL47.zip lot-assignments.tsv tools/metro/agc2-ensemble-source-index.json heavy.json [--apartment-overlay apartments.json]`.
