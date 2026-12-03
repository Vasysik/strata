# World Preview 004 (read-only)

This presentation consumes only the verified original Actions archive 15547627902, run 46761327919 (SHA256 65795593acb2651c78384ebceceae6962204b95c201de03ae9c7b7b44e1ef051). It never executes a producer or edits a semantic source. The immutable A04 pin remains c9f80fcafe6042b4bff0cfdc94149ec36a44284b. WorldId 347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b.

## Build and test

    python build.py /path/to/original.zip /tmp/strata-preview
    python -m pip install playwright==1.55.0
    python -m playwright install --with-deps chromium firefox
    python test.py /tmp/strata-preview

Open index.html, or serve the output with python -m http.server. Source records, original screenshots and diagnostic logs are copied unchanged under source/. A05 may place the entire output directory at history/ in the combined World Preview and link history/index.html. Do not mix with fixture, regenerate genesis, or infer strict producer acceptance. No public deploy.

Actual data: 7 states, 38 events, 47 predecessor edges, two settlements, 6 final parcels, grade +13 cm for selected parcel, 4 final handoff tile pairs, 451 unique vertices / 9 changed. No industrial or megastructure parcels actually generated. Regional map markers are enlarged and historical road/rail paths are not collision geometry. Fine terrain view represents the final recorded handoff only, not a reconstruction of every epoch. Economy values are simulation units.

Frozen adapter-fmt FAIL (exit 1) preserved in source/diagnostics/strict-status.tsv and adapter-fmt.log. Actual capture, original atlas Chromium/Firefox smoke and adapter-clippy PASS do not waive strict formatting. Browser verification of the new presentation is separate from original screenshots. Local Chromium 144.0.7559.96 PASS using inline exact HTML document (file/HTTP navigation blocked by environment); original Firefox PASS is not new-preview Firefox evidence. CI uses actual HTTP localhost and both browsers. Expected index SHA256 5da6ce6f5a2ed1241a7e1df8b784eddeec90326eab8e410ea863115a35e6e393.
