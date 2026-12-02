# Sourced heavy-slab apartment overlay (development)

This runs on parcel `6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f`, the eight-storey heavy form from `d5f44b04`. The original full building is regenerated and checked against raw SHA-256 `2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14`. Neither its stairs nor the original runtime data is altered.

## Exact reproduction

```sh
python3 tools/metro/export_dev_heavy_apartments.py SOURCE47.zip LOT-ASSIGNMENTS.tsv ORIGINAL-AGC2-INDEX.json > overlay.json
python3 tools/metro/test_dev_heavy_apartments.py SOURCE47.zip LOT-ASSIGNMENTS.tsv ORIGINAL-AGC2-INDEX.json
```

Source archive is actual CI 15641783493, SHA `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`. Native western lot assignment TSV SHA `941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63`. Use the original AGC2 cohort index SHA `954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da`, rather than the successor ensemble index. Trim exactly the trailing CLI line feed to get canonical SHA `be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2`, 483175 bytes; embedded domain commitment `de2aed1a39183b589e3aca2d0f380b4bcede97b4c04d793bf845969c855ef11f`.

On exact real inputs: 14 apartments, 56 distinct functional rooms (plus 14 apartment halls and eight structural landings), 70 openings with real leaf state pairs, 70 furnishings, 322 static overlay prisms. The taper has two apartments on floors 1 through 6, one on the narrower two upper floors. Wet rooms stay in the rear wet-service zone; the labeled riser does not claim a slab penetration or physical plumbing. Rooms use separate geometric dimensions and real fittings, not resident identities or historical proof.

## Wire and route

`static_overlay` and each `portals[].state_payloads.{open,closed}` have `positions_xzy_cm`, `triangles_with_material`, and `raw_development_collision_solids` in the same shapes as the heavy form. Exact prism XZ is in millionths of a centimeter, and Y is a centimeter. Each portal records stable ID, both room/landing IDs, hinge, direction, 90° destination, conservative sweep envelope, and interaction anchor. Render both end states from these authored arrays; do not manufacture a collision rect from a picture of a closed door. There is no interactive/animated browser verification. A future door transaction must reject overlap with the player and leave old render + collider state intact on failure.

For the first test use base street-apron waypoints through `ground-landing`, then `apartments[0].entry_waypoints`, then `apartments[0].room_waypoints["00A-kitchen"]` or `00A-washroom`. Reverse within the apartment corridor before visiting the other room. For the negative keep all other leaves in their original open state and set just the `00A-entry` leaf closed. IDs, static/source bytes and start remain the same. The source verifier checks original stair/landing proof rectangles, actual footprints of both leaf poses and mixed states, closed threshold occlusion and a geometrical 62cm clearance tube to each room. It does not replace the real A07 walk or a WebGL proof.

No basement is faked. The terrain under the base plate spans approximately 76539.24–76626.66cm elevation; the slab underside is 76627cm. The maximum existing clearance is under 88cm. A new approved excavation, structural/water checks and access are required before modeling a body-clear basement under this building. A utility sleeve under a separate street is not a basement connection.
