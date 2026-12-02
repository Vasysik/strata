# Source-bound hillside podval (development candidate)

This is the separate, building-local substructure for A04's real epoch-2
housing lot `dd635642…` and assignment `a157365b…`, not a basement added to
the existing `6fed7568…` tower. The old natural-only grammar rejected this
hillside. The authored housing demand is source evidence, not proof this
cellar was historically built or counts as capacity. No public utilities or
historical events are added.

Run from the branch with the exact source inputs:

    python3 tools/metro/export_dev_hillside_podval.py actual47.zip lot-assignments.tsv dev-terrain.json
    python3 tools/metro/test_dev_hillside_podval.py actual47.zip lot-assignments.tsv dev-terrain.json

- #47 Actions artifact 15641783493 ZIP: `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`
- Actual west native assignment TSV: `941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63`
- Original natural DEV-C1 carrier file: `67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c`
- Output without the CLI's trailing LF: `0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b`

Geometry includes the supported stoop and grade-level landing, open
stairwell, 130 cm wide stairs with 29 cm treads and 16–17 cm risers, a 30 cm
raft, perimeter retaining walls, a supported transverse bearing line and
125×215 cm storage doorway, 238 cm general headroom, shelving and repair
bench. Coordinates are X,Z,Y in cm; colliders and indexed mesh use the same
geometry. Route is a geometric clearance witness beginning at the modeled
stoop, not a WASM gameplay pass. A full occupied upper building / occupant
evacuation plan is not included in this substructure.

Only the 14.0×10.5 m building pad in natural DEV chunk (-9,5) requests a cut.
Exact A03 grade over that mask is 76628.27–76749.51 cm; cut target 76510 cm,
giving a depth of 118.27–239.51 cm. Maintain original natural surface and
identity outside the mask; published source records must remain immutable.
Clip source top triangles to polygon boundaries and generate the engineered
bottom and boundary as a separate replacement, not a shape you place on top
of still-colliding terrain. The cut is backed by the offered substructure.
Do not place the stand-alone mesh, portal or trace in game: cut, retaining
structure and collision must be admitted together with an actual building
plan and real route. No such integration or terrain carrier edit is done here.

The candidate rejects exact A03 wet/unresolved or flood-flagged support,
intersection with standing water or modeled channel boundaries within a
conservative 250 cm buffer, and unsupported/blocked placement. This is
surface hydrology evidence, not groundwater, structural engineering, or
an approval to excavate. Missing subsurface evidence needs an explicit
development decision before asserting configured dry-state gameplay.
