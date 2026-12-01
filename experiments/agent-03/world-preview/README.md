# STRATA World Preview (004)

Standalone read-only visualization of actual run 46765808070 artifact 15549667377. No new Rust/JS generation, no modification to frozen 004 producer or root. Stage verifies exact producer ZIP SHA256 and all 240 receipt entries, all 6400 C1 tile hashes and shared vertices, 3200 natural records and 8 selected tile byte equality, 512 query records and CSV projection. The only derived data are lossless vertex grids, sample projections, display range and delta. The 250 m category cells are sample visualization, not inferred high-resolution hydrology. All six grade patches, selected parcel and 239 approach samples use original handoff. No physics or release acceptance claim.

```sh
python3 experiments/agent-03/world-preview/stage.py producer.zip site
python3 -m http.server 8765 --directory site
# http://localhost:8765/index.html
```
The index.html is self-contained for offline viewing; source/ and receipt links work when serving the complete package. GitHub Actions downloads the pinned artifact and independently tests Chromium/Firefox, including layer switches, parcel focus, panning, inspection and mobile. Artifacts: a03-004-world-preview-site and a03-004-world-preview-evidence. HQ/A05 can copy the entire site into a new Pages subdirectory (suggested world-preview/004/); no automatic deployment or root replacement. If upstream artifact expires, provide its byte-identical archived ZIP, never substitute a fixture. Rollback: discard this PR or remove only the subdirectory.
