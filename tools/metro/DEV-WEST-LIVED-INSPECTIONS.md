# West household inspections (exact DEV candidate)

Two original in-world clues, anchored to geometry that already exists:

- **b481** first upper kitchen: graphite marks on the edge of the worktop suggest a household coordinating packed lunches and different shifts. Exact sink/worktop/stove prism 137.
- **736c** first upper pantry: different hands labelled preserves and left one instruction to wait for winter. Exact dry service shelving prism 140.

The model authenticates housing use, fictional source epoch 2, assignment,
decision, nature and street bindings, and the original base and A05 overlay
SHA-256 bytes. These cues are authored fiction. They confer no historical
occupancy, person, employer, exact date, or historical construction status.
They do not imply that individual marks are already drawn on the mesh.

Input order: canonical no-LF b481 base and overlay, then 736c base and
overlay. The four expected SHA-256 values are in `CASES`. To regenerate
the overlay from original data, use the commands in [the West stage](DEV-WEST-HOUSE-STAGE.md).
Use the corresponding original canonical shell records, not the derived
render packages. Run:

    python3 tools/metro/west_lived_history.py B481_BASE B481_OVERLAY 736C_BASE 736C_OVERLAY --verify-tamper

Exact stdout SHA-256 including one LF:
`18f9fbd78f74903f245c35c306b9435a54a13b26ec5ea1f3ecb519abde5bd107`.

The test preserves the exact admission geometry: removes only the four
authenticated superseded deck records; uses each current open door leaf;
proves a continuous 60-by-205 cm standing-body box from the exact authored
room endpoint to the inspect stance; requires one complete source support
deck; requires an unobscured exact eye ray within 160 cm of the surface.
The closed target leaf intersects the independent room-ingress body sweep.
All four one-byte tamper cases reject for the corresponding raw hash.

This is geometry proof, not a native controller replay or browser integration.
The consumer still must lock to identical render/physical revision, current
room, floor, reachable anchor, and actual door/line-of-sight state so it
never offers an interaction from the hall, downstairs, or through a closed
leaf. No runtime, meshes, collision, saves, document/collection, sound,
deck layers, or release were changed.
