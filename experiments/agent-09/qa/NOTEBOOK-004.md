# A09 004 notebook acceptance (QA only)

Frozen A09 eb5dce2. No runtime or semantic changes. Official WorldId 347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b. Diagnostic uses immutable genesis 15547355137, building route 15550447795, storage 15542580370, actual A10 projection 2a5a166. It does NOT fabricate plan.rooms or claim a composed game, and does not activate E1.

Install Python 3.12, playwright==1.55.0, cryptography==45.0.7; python -m playwright install --with-deps chromium firefox.

Diagnostic: see workflow command. Full package (A11, after real staged A10 package exists):

    python experiments/agent-09/qa/notebook_004.py --mode package --package /absolute/path/to/actual-site --a10-dir /exact/a10/experiments/agent-10 --out /new/evidence

Use A10 checkout matching package build.commit. Both browsers by default, --browser to isolate. Package mode verifies official manifest commitments, exact A09 asset bytes, build provenance and full asset hashes; uses A10's original keyboard-only route driver until the canonical apartment, real UI saves and export, then reload, raw IDB public history checks and independent Ed25519/C1 chain verification. The last negative case corrupts only the middle signature in the fresh disposable browser context; requires fail-closed read/boot and exact retained corrupted history, not silent repair. No seed in reports. Replicated=0 and no external network requests. This is a notebook gate only, not full S1 route/release acceptance. Keep frozen A04 fmt failure visible separately.

QA branch not for merge without A00/A11 review.
