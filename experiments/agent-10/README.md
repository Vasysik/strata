# A10 — offline exploration experiment

Status: candidate only; P8-01/02/03/04/06/10/11, P5-12 partial; P1-15 UI spike. None accepted. Base 02e31188172d7fb1af539fd6bc54946d884bf319. Original code and procedural audio, no external assets, no dependencies. Repository license remains owner decision.

## Run
From repository root:
```sh
node experiments/agent-10/test.mjs
node --check experiments/agent-10/app.mjs
node --check experiments/agent-10/audio.mjs
python3 -m http.server 8080
```
Open http://localhost:8080/experiments/agent-10/ in a browser. Enter without account. Press D ten times, then S six times (or use directional buttons). The three sites are revealed only on arrival; the note form stores a marker at the current position. Opt in to queue a draft, refresh and enter again, inspect pending count, export JSON. Escape or focus loss pauses; resume explicitly. Sound only starts after a user click; switch off to mute. Test high contrast, remapped keys, keyboard tab and touch. The grid is a 2D fixture adapter, not A02's renderer or A07's controller. History is an invented causal fixture, not A04 output.

## Evidence
The exact model and test functions were executed in a V8 tool isolate: 52 assertions, including 32 deterministic randomized walks of 200 steps each. Node CLI, browser, screenshot, sound and CI were not executed here. A11: please run Node checks and Chromium/Firefox E2E route, keyboard/touch, focus loss, export, storage disabled/corrupt, safe literal rendering of HTML notes, contrast and audio permission checks; capture real screenshots. No visual or auditory acceptance claims.

## Limitations and integration
LocalStorage is a temporary single-tab store; no cross-tab merge, account, signing, transport or replicated state. Shared notes are unsigned drafts (pending forever); local notes are private and not queued. Invalid saves are preserved rather than silently overwritten; export session to recover manually. Never import fixture IDs as production IDs. A04 supplies HistoryGraph with stable IDs and causal events; A07 supplies validated pose, surface contacts and camera/FOV; A02 supplies rendering and visibility; A01 exports Rust/WASM gameplay state; A09 supplies IndexedDB signed outbox and verified replica acknowledgements; A08 connection state. Replace model, not the renderer. FOV, pointer lock, continuous movement, spatial occlusion/reverb, actual 3D atlas, and cooperative discovery remain open. Audio approximates distance attenuation/stereo pan and indoor/exterior gain, not real geometry. The reduced-motion setting has no animated content to suppress. Accessibility not audited. Rollback: discard experiment branch, no production or prototype migration. Next: contract review, A11 E2E, replace fixture with integrated pose/history and signed outbox.
