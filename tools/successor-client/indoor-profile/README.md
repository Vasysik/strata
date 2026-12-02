# AGW1 ordinary indoor lag: exact archived package A/B

Package: actual Windows-launch fix ZIP SHA-256
`673df5c2922c3ecd282b8d622e1ea46cda51a45e0e30333ffe172b3b5f1d7984`,
Windows Actions artifact 15665667536 from run 46993471840. No delivered
asset was changed. Primary A/B on Chromium 158 headless, WebGL2 ANGLE Vulkan
SwiftShader (confirmed hardware identifiers in both receipts), Linux, canvas
internal 320×180 at Playwright viewport 1280×800. This is a CPU software
graphics test, not evidence for actual Windows GPU/D3D, FPS on user's host,
Firefox, or the separate 00A legacy launcher. Splash/load was excluded.
Keyboard and mouse input were ordinary Playwright events; logging read only
the sealed WASM fields. No QA movement controls or debug teleport.

| Same ordinary 08da action | Baseline rAF p95/p99/max ms | Guard candidate | Baseline → guard readPixels |
|---|---|---|---|
| Street walking | 16.7 / 16.8 / 16.8 | 16.7 / 16.8 / 16.8 | 0 → 0 |
| Approach, pause and backstep ×3, no E | 50.1 / 449.9 / 583.4 | 50.0 / 50.0 / 116.8 | 132 → 0 |
| Settled ground-floor corridor, no E | 33.4 / 50.0 / 50.1 | 50.0 / 66.7 / 66.7 | 0 → 0 |
| Upstairs walk to real kitchen, no E | 33.4 / 133.3 / 800 | 49.9 / 66.7 / 83.4 | 96 → 0 |
| Full indoor return, no E | 66.8 / 483.4 / 800 | 33.5 / 66.6 / 66.7 | 296 → 0 |
| Settled kitchen walk | 16.8 / 16.8 / 16.8 | 16.8 / 16.8 / 16.8 | 0 → 0 |
| Separate real E near the door | 16.8 / 416.7 / 416.7 | 50 / 583.3 / 583.3 | 44 → 52 |

The baseline threshold oscillation is not a real scene change: it remained
revision 1, x approximately -991.4 to -990.64 m, z512.49 m, grounded
structure material. It performed three full GPU stages (132 `readPixels`,
114 texture uploads and 3 buffer readbacks), no physics prepare, no seals.
The first actual swap later sealed on the stair at [-988.539,768.2001,507.533],
taking 194.1ms, directly including 181.7ms in the WASM stage prepare.
Walking back and forth inside caused two more genuine published windows.
Worst 800ms gaps align with 812–813ms main-thread Long Tasks containing
bulk WebGL uploads/readbacks; individual sync readPixels reached 200ms and
461ms in those two worst gaps. App RAF, normal draw submission and ordinary
physics advance do not account for those stalls. V8 MinorGC/MajorGC durations
were ≤10.98ms in the cited normal walk/return phases; this does not rule out
backend draw scheduling for the remaining ~33–67ms gaps.

Source: `west-unified-runtime.mjs` chooses the next physical+GPU district by
X and movement direction without checking actual terrain/room; `tryTransfer`
in `successor-agc2-runtime.mjs` aborts an already-prepared scene when forward
motion stops. Proposed diagnostic-only patch gates initiation and seal on
grounded material=1 (original terrain) and retains at most the already allowed
single audited candidate in a bounded approach until direction resumes.
It does not alter WASM physics or suppress any source validation, GPU audit,
retention or rollback. The interior candidate saw zero same-district/fake
regional rebuilds and still reached the exact kitchen with no recoveries.
The separate E transaction still stages and audits the full scene; this
is an independent performance issue, not solved by the guard. GPU audit
must remain exact; a future partial leaf transaction needs byte-safe proof.

Run from a clean extracted ZIP, in one shell/network namespace:

```sh
python -u PATH/unified/START_UNIFIED.py --qa > url.txt &
# Wait for its loopback URL.
python probe.py "$(head -1 url.txt)" baseline.json --chrome-trace --threshold-repeat
python summarize.py baseline.json --trace baseline.trace.json > summary-baseline.json
```

Pass `--executable` if using an installed compatible Chromium. To reproduce
the candidate, duplicate the extraction, apply `ground-only-guard.patch`
with `patch -p1` from its `unified` directory only, and update exactly the
two matching JS entry digests in that copy of `START_UNIFIED.py` to
`095128ce9acdf6f1363d4cf79b7aee2be9080738385fc17dde053aa7c779fd2b` and
`3391ff155e6dabfdc5bfa7b6149c80343b028679af5fad128db6a9220034bded`,
respectively. Do not remove manifest validation or copy this over a shipped
package. Run the same probe, report software/graphics backend separately.

Separate ordinary-paved-street guard regression also passed. W→M and M→E
sealed on original north road at x -984.420 and -904.990m with exact pose/tick,
zero recoveries, all three matching GPU audits and closed 08da nonce retained;
reached the original hillside approach. This no-E indoor fix does not remove
the cold outdoor stage/prepare cost. See `street-guard.json`.

The exact public URL without `qa=1` and without DevTools tracing also reproduced
it independently: no-E approach max 749.9ms with 308 `readPixels` and zero
physics prepare; upstairs max 750ms with 96 `readPixels` and one physics prepare;
settled kitchen 16.8ms max with no readback. See `summary-public.json`.
