# HEN3 exact historical exterior interaction

Independent successor on exact HEN1/HEN2 08da original inputs. Does not alter HEN2, AGD5, AGC4 or HCL1. Only one existing 08da exterior entry can move. The other 15 leaves remain their exact authored open states; no new physical door asset, hinge animation or alternate structure is invented.

## Exact swing and sightline

Stable original weathered door `b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675`, exact canonical original door object digest `8a8d0813db32dcbdb62e333b61615868a907ddaa4b0b67a648380051a52626ce`. Proven source-known 4×102 cm rectangular leaf spans Y767.85…769.89m. Every exact original closed X/Z vertex maps to the original open set by +90° about (-990.6284, 511.98)m. In hinge coordinates the exact closed box covers x∈[-2,2] cm, z∈[0,102] cm. Full sweep is contained in a conservative exact rectangular prism with 102.02cm radial limit, which is checked analytically in squared source units (no angular sampling). Full guard X[-991.6486,-990.6084]m, Z[511.96,513.0002]m, same leaf Y. Every other actual fixed prism is checked for strict positive-volume intersection with both leaves and this complete sweep. Porch top meets bottom; no ignore-listed jamb or treads and no double-counted old removed decks.

Authoritative eligibility checks position within 1.45m and vertical ±0.18m of authored interaction anchor, grounded body clear of both endpoint worlds **and** complete guard, then an eye-to-current-leaf-center line against all sealed obstacle prisms. Actual crouch and standing offsets are 1.12/1.63 m. Two source C1 cell corner maxima bound terrain under every candidate interaction ray, so neighbor terrain cannot be silently excluded as a possible occluder. Compare actual camera aim/FOV and display prompt in A10 separately; no rendering or browser judgment here.

## Protocol

Same original ordered HEN2 request blobs and limits, but magic `HEN3`; read 0..16 correspond to [HEN2](../historic-live-v2/README.md). 17 last sealed door nonce (initial 0), 18 current eligible code, 19..21 exact **current sealed** leaf center in metres XYZ; 22 actual crouch flag. With no active stage fields 8,12,17,18 return zero, other fields NaN. Near packets cannot change existing sealed leaf. `a07_hen3_{reserve,prepare,validate,commit,abort,rollback,seal,advance,read}`; `a07_hen3_door_prepare(revision,nonce,desired)`, desired 1 open or 2 closed. Return 0 accepted, 1 absent/busy, 2 out of reach/off support/wrong floor, 3 body occupies pose or full guard, 4 stale revision/nonce, 5 invalid or same variant, 6 blocked line of sight. `door_error()` repeats last intent return. Read eligibility uses 0 absent/busy, 1 eligible or actual refusal 2/3/6. True accepted intent consumes nonce/revision including rollbacks. Movement pauses at accepted intent until abort, rollback or paired seal. Provisional center, variant and nonce never leak.

GPU should prepare exact selected authored leaf from the same sealed source, keep prior geometry, and expose frame/advance only after matched paired seal. No continuously moving rendered leaf is part of this ABI.

## Actual live result and reproduction

Compiled `9abdf92938c266efc5f04418dd9c7e2807158112`; test-only controls `575f0ecce32e33d62b771add03ff89eda33a66eb`. Rust 1.85.1 native compile and WASM/Node PASS. Independent local WASM SHA-256 `10f34ae451d0aa3d1be4900577c75b61e1a974c912fdaf63d0811194e92b3033`.

```sh
P=experiments/agent-07/integration/historic-dynamic-v3
cargo +1.85.1 build --locked --release --target wasm32-unknown-unknown --manifest-path "$P/Cargo.toml"
node "$P/test-hen3.mjs" WASM dev-terrain.json BASE.json HOUSE.json
```

From original surveyed street, real body stopped at the exact closed exterior X -990.9485 / Y767.8501, refused opening while in outward sweep. Player backs onto the documented ground side, (-991.197724, 767.750054, 513.368448), where actual unobstructed sight and full body clearance allow transaction. Provisional open rolls back; old pose/variant/nonce stay exact, replay fails. Next valid action opens, but while this same moving body is inside the porch's swept region, close is refused and the actual visible state is unchanged. The player crosses and, with real unobstructed sight inside the foyer (-990.085009, 767.8501, 512.490016), closes. Ordinary reverse walk stops at actual inside contact X -990.3083. This is skin-clear of the **outward** sweep, not a false collider penetration; after moving to chosen foyer stance, same body reopens from inside and continues to original upstairs threshold Y770.6501 at tick 1235. Zero recovery and no teleport. Wrong magic, invalid state, stale nonce/revision, source tampering and near state bypass refuse. No browser or larger historical case claimed.
