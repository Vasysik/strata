# A07 raw successor geometry admission diagnostic

This isolated crate consumes **original compact canonical per-parcel JSON bytes** emitted by the independently pinned A00 development producer. It is not an A01 C1/DEV-CITY codec, an A05 BuildingPlan, a GPU acceptance digest, a WASM/browser bridge, or a full-world physics admission. No existing A07 packets or 004 source identities change.

## Trust boundary

`SourcePin` comes from an independently trusted host/manifest: planning context, original metro ZIP SHA-256, native lot-assignment TSV SHA-256, parcel ID, nature-tile SHA-256 and exact raw parcel SHA-256. Do not construct it from the JSON being admitted or round/re-serialize JSON in JavaScript. ZIP and TSV provenance are supplied externally; the inner parcel payload does not embed those fields. This crate verifies the raw hash, canonical ASCII compact JSON, parcel/nature/source scope, recomputes the A00 decision-domain hash and checks every shape. In the typed projection a local collider ID binds the decision, exact byte digest, and ordinal. It is not a canonical collider ID. Projection accepts only four-point strictly convex vertical extrusion with denominator 1,000,000; all original numerators are retained through integer frame rebase. No AABB fallback.

`decode(raw, pin)` returns a typed projection. `apply(world, frame, projection)` performs the solver's actual geometry validation and adds the solids to an already frame-local world, preserving the existing player box and swept clipper. Material 2 is a diagnostic contact tag, not a certified source/render material mapping. Doors represented by physical gaps may be measured in future integration, but this crate neither projects portal metadata nor certifies full routes, support/grade/egress, live replacement, or overlapping building/terrain authorization.

## Reproduce native source diagnostic

Use Rust 1.85.1. From repository root:

```sh
cargo test --manifest-path experiments/agent-07/Cargo.toml
cargo test --locked --manifest-path experiments/agent-07/integration/successor-admission/Cargo.toml
cargo run --locked --manifest-path experiments/agent-07/integration/successor-admission/Cargo.toml -- RAW.json CONTEXT ZIP_SHA256 ASSIGNMENTS_SHA256 PARCEL NATURE_SHA256 PINNED_RAW_SHA256
```

Actual fixture provenance: A00 producer `99419c3a017dae243df506389ba55152fd51e305`; #47 ZIP [15641783493](https://github.com/Vasysik/strata/actions/runs/46948328207/artifacts/15641783493), SHA-256 `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`; verified native lot-assignment TSV SHA-256 `941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63`. Use `module.open_region(zip_bytes, tsv_bytes, (-1, 0), 1, 65000)(parcel)` then `module.canonical(value)`; output has no final newline. The combined A00 decision package content hash `3441aa270ee54cd749a90004a8e4a0b6d5b54f811473e32895a646e18bacc0e8` is separate from below raw byte pins.

- Planning context: `93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0`.
- Nature sample hash: `8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7`.
- Housing parcel `c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9`, raw `439e2d8af94efede1c7887132dfabdaea9949081a260382e22e11a23724afd7b`: 127 oriented source prisms, 1,004 fractional XZ values.
- Workshop parcel `2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb`, raw `cb1086091b364c2631a408b972b55ca63393361e00f16eadab729d26f583231e`: 50 oriented source prisms, 400 fractional XZ values.

On both exact records the native diagnostic validates all prisms, probes one real oriented wall with the existing controller and checks the measured face gap and no recovery. One modified input byte is rejected against the original pin. This is a geometry-direction proof, not a complete browser route.

## Required before active browser admission

Validate the separate local C1 terrain carrier bytes against their independently pinned source ID and exact invariant seams; keep it distinct from world 004 and the metro planning context. Compare independently verified renderer and physics admissions over the same expected source parcel/coverage set and exact raw digest; render's integer tessellation requires actual bounded visual/collider residual measurement, never collider rounding. Apply geometry inside proposed world preparation, with old world retained on mismatch, stale input, invalid source, or blocked physical pose. Keep AS07/AD07 behavior/bytes fixed; use a distinct successor-only transport with no AABB compatibility fallback. Browser must remain unadmitted until atomic paired preparation and actual Chromium/Firefox motion and teardown are tested.
