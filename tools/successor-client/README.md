# A10 generated architecture intake

This DEV-only A10 component connects a verified, on-demand parcel producer to the existing A05 asset reader. It does not generate nature, lots, plans, materials, meshes, colliders, or terrain. No release package, browser route or WorldId is accepted by this change.

## Contract

- Open with a pinned DEV A01 codec, the production A05 `openArchitectureAssets`, and three pinned IDs: the architecture DEV context, the exact nature context, and the exact planning context. These are independent fields; never substitute one for another.
- `expectedPlanHash(parcel, {signal})` returns the parcel's 64-hex source hash from an admitted chunk-plan index or a pinned authoritative generator. Do not populate this reference from the same unverified byte provider responding to this request.
- `resolveGeneratedParcel({contextId, natureContextId, planningContextId, parcel, mode, signal})` returns those IDs and the parcel, the A05 catalogue descriptor, and a `readRecord(file, {length, sha256, signal})` function returning exact bytes. It runs only for requested parcels and modes. In far mode it may return the same metadata inventory but must not materialize or emit interior geometry or colliders merely to read the exterior.
- Descriptor fields: `parcel, contextId, sourceHash, planLength, planSha256, colliderLength, colliderSha256, meshes[{hash, rawSha256, file, length, part}], colliders[{hash, offset, length}]`. Record names and format are exactly those admitted by the current A05 reader and A01 codec.
- `load(parcel, 'exterior', {signal})` yields validated plan and exterior-only meshes for horizon rendering. `load(parcel, 'complete', {signal})` yields the validated plan, all meshes, and A07 input collider records. The two lanes are separately bounded and serialized, with a combined queue limit. The consumer must abort obsolete requests. Window transaction, camera, spawn and actual renderer/physics admission remain A10 responsibilities.

## Gameplay wiring after producer handoff

The isolated successor entry must explicitly select a new development package, without altering legacy `dev-city-offline` or copying its constants. The normal player path is `s1-app.mjs` → `runtime.mjs/openS1` → `city-runtime.mjs/openCity` → source provider → existing A02 renderer + A07 transaction.

1. Supply a bounded spatial index with authoritative source tile and parcel-plan commitments. Replace the legacy full-catalog enumeration in the successor horizon scheduler by bounded occupied chunk queries. Use new material bindings to the exact A05 source hashes. Make boot validate the new receipt without hardcoded legacy counts.
2. In the successor source's physical window build, acquire the verified tile/parcel closure and `load(parcel,'complete')`. Feed the same verified plan hash and bytes to renderer records and A07 `physicalPlans`; keep independent GPU readback, staging, rollback and pose preservation. In its horizon provider, acquire only `load(parcel,'exterior')` with the renderer's abort signal, and pass no collision inputs to the horizon.
3. Before game boot, require actual source-bound terrain in the A02/A07 byte contracts, built walkable transport and approach profiles, and the actual A05 rotated plans/material lineage. A03 #45's map-only terrain is insufficient; #47 lot/route proposals are insufficient. Do not silently substitute 004 or the prepacked 63-building source.

Until those outputs exist, no successor player entry should claim to land. This component is tested as a consumer only.

## Run the regression

Download the original ZIP from GitHub Actions run 46948105259, artifact 15643351911, SHA-256 `5e3816b12c2d8563587fbe6b7ce82672801df3e1a51531235c0ce2b9a39505a8`. Verify and extract it, then run:

```sh
node --check tools/successor-client/generated-architecture.mjs
node tools/successor-client/generated-architecture.test.mjs /path/to/extracted/city
```

The test pins city build manifest `4c302e402912a3c95961c58a38ffd9c741049be7e17699200b4bd93cdbd4e6fb`, verifies actual A05 record bytes against it, and executes the original WASM codec. The old city is a regression fixture only, not a successor visual, route, or performance claim.
