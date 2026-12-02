# Exact East flowing stream: mixed-source staging bundle

```sh
python3 tools/metro/export_dev_mixed_stream_patch.py actual47.zip > mixed-stream-patch.json
python3 tools/metro/export_dev_mixed_stream_patch.py actual47.zip --verify mixed-stream-patch.json
python3 tools/metro/test_dev_mixed_stream_patch.py actual47.zip
```

Source: #47 artifact 15641783493, archive SHA-256 `1b3d72ae…124b4c17`.
Result canonical commitment `a834b664da6d733f5313bc46ed7099959aa1cc6bf8ef7c75b3c8720a2d2b2756`
(domain/tag + canonical payload, not the raw file SHA).

## Consumer contract

- Four patches are one atomic submission, signed chunk XZ `(1,28),(1,29),(2,28),(2,29)`.
  Positions are **X,Y,Z** rational-centimeter strings. Parse exactly before local float conversion.
  Terrain and flowing water are separate indexed surfaces with +Y/up orientation; each patch
  includes the unchanged terrain outside the cut, the engineered banks/bed inside it, and
  separately indexed water. Never draw original top terrain over the cut and never turn the water
  surface into a terrain collider. Original standing surfaces or unrelated centerlines are not changed.
- Every internal XYZ seam and each bank shoulder matches exactly. Tests require complete oriented
  terrain coverage without interior hanging edges, reject stale/partial/duplicate/reordered or
  re-committed substituted geometry, and bind all original 32-byte A03 corner records and their
  original wet flags. The older C1-compatible dry producer rejects all four exact cells. These
  are authentic successor mixed-source surfaces, **not** substitute dry A07 C1 records.
- Both longitudinal openings at `z=280000,300000 cm` have exact open XYZ profiles bound to
  immediate original downstream/upstream records. Outside neighbors do **not** match the cut
  at those ports yet. First create connected port continuation packets and separate C1 successor
  mixed provenance/A07 support. Import verifier proves staging only, not runtime acceptance.
- Actual west/outboard bank screen: 180 m × 2 m, X=19000 cm, Z=281000..299000 cm, 5 m minimum
  lateral distance from cut. Control centerline starts Y=47894.60 cm and ends Y=47280.20 cm;
  continuous maximum source gradient ≈53.45‰ (5.35%). Full corridor avoids checked authored water
  triangles/nominal channel corridors, road strips and lots. Coarse conservative wet flags still
  apply; no groundwater, flood clearance or collision admission. This is not adjoining the
  current playable footprints. Do not initialize a player here until there is independent runtime
  and approach admission. No 004 content is used.
