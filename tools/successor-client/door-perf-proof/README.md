# Isolated AGW2 door staging experiment

Not a player change, release, or merge request. The script patches only the renderer in a disposable copy of the exact AGW2 Windows-derived launcher. The unmodified player's SHA is checked before an opt-in patch, and the launcher is re-pinned to that candidate; the production launcher is not modified.

Baseline: guarded AGW2 002376fe7eb757df9803918680250c505277b46d; Windows ZIP SHA 673df5c2922c3ecd282b8d622e1ea46cda51a45e0e30333ffe172b3b5f1d7984. Chromium+SwiftShader, Firefox+Mesa/Xvfb. A07 and A02 WASM and all source commitments stay exactly the same.

GPU path admits one existing leaf, same slot/length/layout, changed source state, otherwise falls back to full staging. It creates a separate staging buffer, copies the previous VBO on the GPU, uploads only leaf bytes, then reads BACK EVERY VBO BYTE plus every atlas on the GPU. All previous independent batch, material and source-catalog assertions remain. Each bounded atlas slice restores its GL bindings before yielding. The active GPU slot is never overwritten. There is NO cached CPU receipt in place of a GPU assertion.

Ordinary move/look + E closes, opens and closes 08da. Each transaction checks authoritative latch, nonce, identical exact pose/tick across A07 prepare/seal, unchanged texture digests, one changed ground-truth GPU batch, expected vertex upload extent and count of all fresh GPU atlas reads. A negative test flips one bit in the isolated candidate's non-door range, expects explicit refusal, no seal, unchanged nonce, and an identical live scene on an independent full GPU audit. Every case emits its own JSON. E-key to observable latch, A07 prepare to seal, and max inter-frame gap are separate. No claim of smooth/instant interaction or unmeasured hardware performance. 
