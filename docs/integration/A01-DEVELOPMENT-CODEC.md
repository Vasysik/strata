# DEV-CITY-v1 — explicit non-release architecture codec

A01 proposal for #36/#39; no official C1 extension approval, no new official WorldId.
004 remains pinned. Original schema-1 type 4/6/7/10 decode, record hashes, geometry
validation and 004 bytes are preserved. Schema 2 uses separate APIs and hash domain;
never pass a development record to a C1 decoder or label its source hash as C1.
Existing 004 TerrainTile and TerrainQuery retain source WorldId and original hashes;
a development client must keep terrain source context separate from development plans.

## Context and provenance

`records::development::DevelopmentContext::new(&source_manifest, city_sha256, grammar_sha256)`
requires nonzero exact raw SHA256 commitments. Verify original source genesis separately,
verify exact city/grammar bytes via `verify_inputs`. Descriptor is 232 bytes:
ASCII STRDEV01[8], exact original C1 manifest[160], city SHA256[32], grammar receipt
SHA256[32]. Derived local test manifest namespace STRATA-CITY-DEV1, same seed,
parameter commitment, coordinate limits, final epoch, revision1, generator field =
SHA256(descriptor). Its world hash is a **development context ID**, never an approved
world. It exists to reuse ObjectKey and shared integer bounds; descriptor is not an
official generator source closure. No recursive dev source. No s1_manifest build.

`cargo run --locked -p strata-world --bin dev_city -- context SOURCE_MANIFEST CITY_JSON GRAMMAR_RECEIPT OUT`
writes context.bin, dev-manifest.bin, development.json (canonical_world=false).
Use exact descriptor, not a reconstruction from unspecified JSON. All consumers pin
expected context ID from independently verified metadata. Any changed city or grammar
receipt yields a different context, do not mix records across revisions.

## Development type 4, schema 2

Rust `DevelopmentPlan { plan: BuildingPlan, ... }`, `encode/decode/hash(&ctx)`.
Prefix schema:u16=2, context ID[32]. Existing BuildingPlan **body** unchanged:
id, parcel, history, origin, bounds, classification:u16, floors:u16, components,
rooms, portals. C1 schema1 remains classification1 only. DEV classification 0 =
unclassified parameterized design (proposed), 1..6 optional A00 initial labels.
No floors or massing chosen by codec. All legal 1..256 above-ground floor counts
are independent of classification; sections 1..256, basements 0..256, existing
geometry counts/bounds and component roles/portal codebooks retained. Actual
grammar technology/site/capacity/engineering feasibility is producer responsibility.

Append in exact order (LE; optional is strict u8 flag):
source_building[32], state_event[32], natural_anchor Vec3, parcel_birth_epoch:u32,
construction_epoch:u32, state_epoch:u32, previous:option(source_building[32],
construction_event[32], construction_epoch:u32), brief_hash[32], design_lineage[32],
technology:u16, sections:u16, basements:u16, gross_area_cm2:u64,
programs:vec count u32 <=9 of (purpose:u16,capacity:u32) sorted unique.
Purpose 1 housing,2 civic,3 school,4 clinic,5 retail,6 workshop,7 warehouse,
8 heating,9 substation. Technology 1 low-rise,2 panel,3 frame,4 advanced frame.
Multiple programs support mixed use; capacity units from exact brief, not guessed
by codec. Technology categories are not geometry presets. Unknown codes reject.
Brief hash raw SHA256 of exact upstream causal design brief bytes, verify_brief
checks exact bytes. design_lineage is the exact nonzero upstream lineage ID;
no fabricated source identity. No structural engineering certification.

plan.parcel and plan.history are exact A04 dev DTO parcel/construction-event IDs,
NOT C1 aliases. plan.id must equal existing ObjectKey Stage::Building(parent=source
parcel, anchor=immutable natural anchor, birth=construction_epoch, slot0) in this
explicit development context. source_building is the distinct A04 DTO construction
subject. State epoch/event do not change BuildingId; replacement gets new birth ID
and explicit earlier predecessor if applicable. Changing context changes all IDs.
A04/A05 still must resolve source IDs/epochs/event subject/predecessor/brief against
actual same-city dataset, verify parcel/road/terrain and geometry feasibility.
The codec checks internal constraints, not external referential integrity.

DEV source hash = SHA256(ASCII STRATA/record/DEV-CITY-v1 || NUL || type:u16 LE ||
exact schema2 bytes). Same logical type4, new domain, not C1 sourceHash.

Browser `openDevelopmentArchitecture(wasmBytes,{context,contextId})` from
`crates/strata-web/www/development.mjs`: verifyPlan(expectedSourceHash, bytes),
close(). Rust codec fully decodes; WASM validates against independent expected
catalog digest with bounded 8MiB plan input. Native record cap 64MiB. No JS
canonical parser. A02/A07 must explicitly integrate v2 source verification before
publishing shared GPU/collision sets; old APIs deliberately reject v2. A10
namespaces development sessions/notes separately and keeps E1 disabled.

## Development geometry type 6/7

`DevelopmentGeometry::new(&ctx,&decoded_plan)` computes the actual v2 plan
hash. `encode_mesh/decode_mesh/mesh_hash` and
`encode_collider/decode_collider/collider_hash` use schema2 + context ID,
existing type6/7 bodies, the same separate DEV hash domain with tags 6/7.
Mesh spans must name an actual component, vertices must be within its global
bounds and use its material; collider shape0 must equal the exact component
global AABB even with different origin. All old structural limits apply.
This proves source binding, not complete coverage, winding or physical route;
A05/A02/A07 still own those gates. Terrain type10 stays original source C1.
Browser verifyMesh(hash,planBytes,meshBytes) and verifyCollider likewise
validate with exact supplied v2 plan; combined input <=8 MiB. No C1 alias.
