# AGC4 exact-byte fixed interior near admission

Separate local successor-only ABI, no AGC3/AGC2/AGS1 or 004 changes. Full exact AGC3 terrain, expected parcel closure, ground support, cross-/same-parcel positive-volume rejection, and static 3,600 effective prism limit are preserved. One original authored overlay adds components to the already admitted tower on C1 carrier `[-10,4]`. The trusted bindings are full original bytes, A05-content domain digest, tower raw/decision, native assignment/epoch and A03 nature. This local admission does not grant canonical A05, 004, E1, basement, generalized hinges or user interaction.

## Exact live packet and state

Byte order and existing u32 little-endian length-prefixed blobs match AGC3. The header changes magic to ASCII `AGC4`. Immediately after original entry-code u32 and before the C1 manifest, add new LE u32 immutable fixed variant:

- `1`: all 70 exact selected leaves open.
- `2`: same static world and leaves except sole `00A-entry`, id `55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce`, selected from exact closed state.

After original final parcel, append one u32 length + all 483,175 original overlay bytes iff certified source roster contains tower `6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f`. No overlay prefix, zero blob, or trailing bytes are permitted for a tower-absent window. A variant is still required and immutable across window swaps. Re-open a new session to choose another fixed fixture; no dynamic state operations exist.

The entire pinned overlay is presented alike when the tower is rostered. Projection uses closed exact X/Z membership per prism, retaining the whole chosen prism for collision. Exact expected near overlay counts west/mid/east: 48 / 392 / 0. Existing AGC3 windows and original geometry are otherwise unchanged. No AABB replacement.

Exports `a07_interior_{reserve,prepare,validate,commit,abort,rollback,seal,advance,read}` preserve AGC3 return and transaction conventions, including inability to advance unsealed state, live pose clearance/support, and invisibility of provisional state. `read(0..11)` keeps previous interpretations. `read(12)` returns 0 if overlay absent, or the original selected variant if the committed near contains any overlay. `read(13)` reports the exact overlay prism count. Both show old state until paired seal and after rollback; initial unsealed no-active reports 0 for both.

## Reproducible actual-scene check

Use exact original AGC3 dependency recipes for C1, 37 parcel files and certified ensemble index, plus the exact native/WASM AIP1 original authored overlay SHA-256 `be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2`. Do not substitute a synthesized JSON. Test source `dc4c30cc62cc81f16d6702fdc0ad0ac8ede294cb`.

```sh
P=experiments/agent-07/integration/fixed-runtime-v1
cargo +1.85.1 test --locked --manifest-path "$P/Cargo.toml"
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-fixed-runtime.mjs" WASM dev-terrain.json ENSEMBLE-INDEX.json PARCELS-DIR EXACT-APARTMENTS.json
```

The actual Node WASM verifier checks independent fresh sessions for all-open and one closed, exact paired checkpoint prefix and close approach stopping, old full heavy/civic routes, overlap replacement preserving pose, rollback, and malformed/stale/hypothetical dynamic inputs. An AIP1 diagnostic or route PASS is not browser integration; CPU/GPU bind the same selected source state before paired publication.

## Verified actual results

Locked Rust 1.85.1 compiled natively and as wasm32. With canonical remapped build paths, actual WASM SHA-256 `e9436a06faaf336a905e6e62a2e5b5e4d6012ac7cba3f00e4c4d3a9020dc6eb4` independently accepted the 37-site source roster and exact overlay. Total active counts 3,132 west → 3,516 middle → 500 east; only 48 → 392 → 0 come from the overlay.

- Whole-window runtime: 11 invalid packets/transitions rejected. Successful replacement retained physical pose, provisional values stayed hidden, rollback restored the prior window. The same actual supported heavy and civic movement controls remain 158 / 19 checkpoints and 2,671 / 862 ticks respectively, zero recovery.
- Real ground → apartment 00A kitchen and washroom all open: unchanged 41.209 m, 1,218 ticks, 22 checkpoints, no recovery. Sole 00A entry closed: same observed checkpoint prefix; stops at checkpoint 13 after 30 stationary ticks on original floor, exactly 0.3001 m from the authored closed leaf.
- Complementary actual street proof `83bbc116ba20e20c41f5fc0337516ff4e7bd100c` (`test-fixed-street.mjs`; argv as above but road path before overlay) ran on the same exact wasm: 148.044878 m / 4,371 ticks, unchanged naturally supported movement and seam poses, no recoveries. Real west → middle and middle → east comparisons happen at ticks 837 and 4,114. Mid → east commits invisibly, rolls back to the whole prior overlay, rejects the rolled-back revision, then seals the retirement without changing feet or tick state. This test sends no pavement colliders; the visible street remains a renderer concern.

These are native build and exact Node WASM execution results, not a browser release or performance acceptance.
