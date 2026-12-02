# Exact west b481 and 736c interior contours

Independent follow-up to 08da; no original A05 geometry, WB physical paths,
AGW2 packet, doors, renderer, or game controls are changed. Both exact
broader homes had collider-only ground slab tops and roof undersides.
Visible ground resolves to the existing architectural slab, not to a new
physics layer or raised plane.

| Parcel | Ground face / roof soffit (cm Y) | Minimum native ground below slab | Native windows | Top partition joins | Service jamb profile |
| --- | --- | --- | --- | --- | --- |
| b481 | 76963 / 78363 | 10.5136 cm | 49 | 21 | Kitchen cream return; two-tone WC enamel |
| 736c | 76746 / 78146 | 10.5098 cm | 49 | 24 | Painted kitchen return; deliberately deeper uncovered pantry jamb |

Ground and wall treatment is source-fit but modeled: b481 mottled terrazzo,
olive enamel and pale sage; 736c worn brown linoleum, ochre dado and warm
chalk. Both original window arrays still have their real openings (recess,
sill, head and 2 cm sash), with transparent geometry for only each exact
first-upper kitchen pane as an explicit visual scenario. No historical
condition or physical barrier is claimed. Unsupported windows or service
doors report typed ambiguity rather than inserting decorative fake openings.

The separate `service_door_reveals` batch uses only real kitchen/WC or
kitchen/pantry source lintels and their already-existing adjacent jambs:
five of each role, measured exact depth and original width, no repeated
fake frame over a live door. Every visual reveal was checked against both
fixed states of every original leaf and along the supported 60×205 cm
walk envelope, including the original threshold, stairs, and all rooms.
The producer's ordinary standing rays verify an unblocked translucent
kitchen sightline, next opaque plaster wall, and a real ground floor from
the old vestibule. Browser materials and pixels remain separate work.

Wire arrays `opaque`, `service_door_reveals`, and optional `translucent`
carry X/Z signed numerators divided by 1e6 cm; Y is integer cm. Only use
working depth-tested blending for glazing; otherwise defer it. No
`raw_development_collision_solids` are emitted. The same original house/base
pins consumed by WHP/AGW2 apply, so this visual packet is only a future
additive stage. It does not replace the earlier 08da packet.

    python3 tools/metro/export_dev_west_interior_contours.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json
    python3 tools/metro/test_dev_west_interior_contours.py source47.zip assignments.tsv tools/metro/agc2-cluster-index.json

Official native input ids as in [historic-house source producer](DEV-HISTORIC-HOUSES.md).
Raw no-LF audit SHA `5df0242699e57b83ddd48817719a1314945753c904ab226c756c7fae5dd0f8b9`.
Per-house no-LF raw b481 `c89a1b68afad24eed6e7e56a9417f754aa12aef7d874cdfd3143aa3bdf3d58ed`;
736c `d4fa17b5b74cc5749f605e5f5d5631130446db4b357229a10bb269b8a029dbc6`.
