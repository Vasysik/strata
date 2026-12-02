# WPD1 dry approach to the authentic west pond

Separate source-bound local A07 runtime. No old dry or 004 changes, no new cut/river/channel, no swimming and no walkable water surface. Stage admits only support for the final real original road strip and its narrow natural bank approach, not the whole old city, entire 364 m mapped circuit, whole mixed-region walkability, or browser visuals.

## Source and closure

Actual producer `22330c952ba7deffeca7555ec4111adff3862a32:tools/metro/export_dev_west_pond_access.py` reads exact #47 artifact 15641783493 (ZIP SHA-256 `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`) and original DEV dry carrier `dev-terrain.json` SHA-256 `67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c`. Strip only CLI LF, exact pond raw 22,128 bytes SHA-256 `e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03`, domain content `d90444c4c2ad0eb25538596d8f3f87623e42b62a31aeeaf459cf5e24a40275bc`.

WPD1 rechecks all eight source chunks including original 32-byte corner wet/mask/height fields, exact same triangle interpolation/quantized heights independently reconstructed from them, all 13 adjoining height seams (2 dry-to-mixed, 1 dry-to-dry, 10 mixed-to-mixed), and the two exact original dry vector witnesses. Dry records stay immutable and verified C1. Mixed chunks are **not encoded or relabeled C1 dry**; validated local adapter uses A07 material 3 for their unmodified natural triangles. There are exactly 21 original standing water faces at Y755.98m carried as separate verified source metadata, zero water collision shapes. Both wet masks and unknown continuation beyond original south boundary remain explicit. Renderer must not use collider enumeration as water faces or fabricate a bank/dam.

Footprint guards the whole 0.30 m stand/crouch horizontal body at >1 cm margin, in either source strip. Feet x,z must lie in road x[-924.69,-900.31]m and z[399.51,400.49]m, or natural x[-900.69,-899.31]m and z[315.31,399.69]m. Corners are traversed inside the overlap, not by jumping across an omitted patch. No pretense that terrain outside the corridor is admitted dry or traversable. An independent static cross-check also found zero projected intersections of the final actual road strip with the 5,881 old ensemble prism bounds (not a full city mount).

## Paired ABI

ASCII WPD1 + LE u32 monotonic revision + four LE u32-length-prefixed immutable blobs: original 160-byte C1 manifest, exact dry `[-10,4]` type-10, exact dry `[-9,4]` type-10, exact raw pond JSON. Limit 64 KiB. The tile raw SHAs respectively `037fb3f0ad00ead5f912c9fc0f3b40e0121ee18f42475b2152f169675d62014b` and `e599c8768214362c58ffbda39968b3eaea0e769c69d80b592657e425d3f4b313`. Uses unchanged measured controller. Source spawn anchor (-924.63,762.26,400.38)m, actual feet (-924.63,762.16601,400.38)m, camera start toward +X if needed.

Exports `a07_pond_{reserve,prepare,validate,commit,abort,rollback,seal,advance,read}`. Reserve nonzero address for bounded input. Prepare consumes bytes; txn functions return zero on success. Read previous revision/pose until paired seal, no provisional movement, rollback old or none and consumes stale revision; live safe input prepares with previous pose verified. Advance physics flags 1 sprint, 2 crouch, 4 jump, 8 unfocused. Over-bound input leaves pose and ticks unchanged, reports read(7)=1 without changing active state.
Read fields: 0..2 feet XYZ m; 3 grounded; 4 sealed revision; 5 ticks; 6 recoveries; 7 blocked; 8 active; 9 mixed count8; 10 source dry count2; 11 physical water faces0; 12 dry-route guard active; 13 contact material (1 dry original, 3 mixed original support); 14..16 authentic eye target XYZ (-900,755.98,301.5)m; 17 authentic northern shore Z ~303.0201m; 18 retained source water face count21. Renderer must verify and stage actual water mesh and actual untouched C1/Mixed terrain in the same revision, not a fallback plane; no GPU code here.

## Observed verification

Compiled `8c952fe32154c669c5e94520570cde41419e25be`, final check-only `906183e9be580076add1f9291b77b5edde058e75`. Rust 1.85.1 native compile and live Node WASM PASS (local SHA-256 `2808c3472bb3cdd3aa428c4eae884ff46145f4737ecef9494c957237b0db602e`).

```sh
P=experiments/agent-07/integration/west-pond-v1
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-pond.mjs" WASM dev-terrain.json west-pond.json
```

One real body walks 109.3423279m / 3,228 fixed ticks, zero recoveries, across the final bounded source street strip to natural bank at (-900.00019,756.74639,315.36831)m. Actual old-dry/mixed north-south crossing at tick 728 with observed vertical change 2.035 mm; max per-tick vertical 6.30 mm, maximum exact terrain support residual 3.45 cm. Full-eye ray from actual stop to authenticated near-shore point has minimum clearance 9.15 cm across all A07 piecewise terrain triangle breakpoints; this is not browser-visible water evidence. Sixty additional southward commands at the conservative bound preserve exact pose and ticks; rest >12m north of actual water. This rejects **attempted travel toward water/outside certified strip before contact**, not realistic shore swimming or a physical water barrier. Actual mid-mixed rollback and reseal preserve pose/support; corrupt original bytes, reversed exact dry records, self-rehashed bad mask, stale revision and trailing bytes reject.
