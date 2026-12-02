# Source-driven residential interiors, independent DEV candidate

The same bounded planner reads 3 actual parcel/assignment cases from the
original AGC3 shell exporter. It measures each shell's floorplate, source
door aperture, deck, orientation, usable facade windows, and natural approach.
Width and depth trigger differentiated room programs. This is not a blanket
replacement for either the rest of the city or the existing AGC4 / HCL1 proofs.

| Actual parcel | Width × depth | Scope | Mode | no-LF canonical raw house SHA256 |
| --- | --- | --- | --- | --- |
| 08da54c5… | 1191 × 778 cm | 3 floor units | compact two-room, combined wet | `319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32` |
| b4814ec6… | 1587 × 773 cm | 5 floor units | broad two-room, separate WC | `6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402` |
| 736c04e2… | 1587 × 980 cm | 5 floor units | deep two-room, separate WC and pantry | `9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89` |

This is 13 modeled floor units, 93 room records and 83 physical fixed-state
doors. The models preserve original facade, piers, base and roof and replace
only named intermediate **collider records** that originally sealed the
stairs. Original outside visual geometry is unchanged. The new floor mesh
includes the corresponding open core decks. The simulated bearing spine
touches the original ground slab and carries the modeled switchback flights;
new interior room boundaries are non-bearing partitions. We make no real-world
structural certification or guaranteed housing capacity claim.

Each house has a natural source approach + supported modeled stoop, a weathered
outward-opening 108cm exterior leaf into the shared vestibule, and separate
interior apartment entry doors (not a claim of a second exterior climate
vestibule leaf). Stair paths use 112cm flights, 32cm treads, 17–18cm risers,
124cm midlandings, same wet-stack footprint on every floor, and literal
daylight apertures of inherited facade. Geometry-only sweep checks examine
the source door, each stair and every apartment room through the open states.
Every door has an exact physically blocked closed-route witness. Do not claim
interaction, A07 CPU/WASM, browser rendering, or fire or lift compliance.

For the first physical/browser probe use `08da54c5…`. Its source ground pose
(X,Z,Y cm) is (-99999.84,51249,76793), stoop pose (-99091.84,51249,76785),
and foyer (-98996.84,51249,76785). Exterior door ID
`b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675`.
Use `street_route`, then `stair_paths[0]`, then the target path in
`apartment_routes[1]`; switch only the exterior leaf to closed for the
negative. All route X/Z values have denominator 1,000,000; Y is integer cm.
Use the base raw hash and exact removed collider digests as transition gates.
Select one of each door's state meshes and solid together; fixed states are
provided, not interpolation or solver admission.

## Sources and scope

- Госстрой USSR [II-Л.1-62 NЭБ catalogue](https://rusneb.ru/catalog/000199_000009_008316132/)
  and [issuer text facsimile transcription](https://meganorm.ru/Data2/1/4293800/4293800719.htm):
  §§1.21, 1.35/Table 3 and 1.37, §§2.9 and 2.14.
- Госстрой USSR [II-Л.1-71 NЭБ catalogue record](https://rusneb.ru/catalog/000199_000009_008316368/),
  [issuer publication scan](https://www.gostrf.com/normadata/0/4294820/4294820801.pdf)
  and [issuer consolidated text](https://meganorm.ru/Data2/1/4293823/4293823188.htm):
  §§3.12, 3.39, 3.42–3.44, 3.49–3.51, 5.13/Table 12, 5.17.
- Source epochs 1 and 2 are fictional and cannot name civil years or climatic
  construction zones. The selected room, door, kitchen, wet stack and stair
  dimensions are modeled historical benchmarks, not as-built norms. Exact
  municipal building series, insolation calculations, formal dwelling area
  schedule, cast structure approval, climate-specific features and retrofit
  date remain unproven. Combined wet follows the compact modeling option, not
  a declaration that these dwellings satisfy all Type A dimensional limits.
- Locked 8-storey 6fed +20.75m top and missing lift are a review item under
  applicable II-Л.1-71* §4.16 edition/climate, not retroactively date assigned
  or changed by this patch. Houses on piers do not inherently have, nor forbid,
  basements. Groundwater/weather, excavation and load route need separate proof.

## Reproduce

    python3 tools/metro/export_dev_historic_houses.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json
    python3 tools/metro/test_dev_historic_houses.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json

Use the original #47 Actions artifact 15641783493 archive SHA
`1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`,
west native assignment SHA `941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63`,
original cohort index SHA `954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da`.
Manifest no-LF raw SHA `4e7ced8ea86b4adee658207819c8711cfcb6081602ab1eb224870ebf7bad2f79`.
