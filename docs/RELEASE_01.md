# STRATA 0.1.0-preview.1

This early playable candidate is not the 1.0 roadmap acceptance. It retains the exact 63-building development context `23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70` and original 004 source terrain.

Source A10 #15 at 73af0048f47e7f4774027dfe94f4354f15d01b7d, run 46892902185, artifact 15610591340, SHA256 3d2ff1ea3069bdf98df5ac2c18ccd2610cca842caf4d0fbde220dd84cec608ca. Compose, ordinary Chromium/Firefox routes and closed loopback presence passed; both 30-minute soaks failed at actual waypoints near chunk boundaries. This is a known unresolved defect, NOT a waived or passed gate. Strict frozen A04 failure and 1.0 gates remain open.

HQ staging verifies all 937 original asset hashes. It adds a render-only map from all 3200 admitted source natural tiles, checks all shared vertices, includes seven historical frames and exact current building extents and transport paths, and changes only the HTML and map presentation hook among existing assets. No official WorldId, geometry, controller, storage, network defaults or producer bytes changed. Map coverage 8 x 4 km only; no fabricated geography beyond this extent. New organic layout and nature candidates #44/#45 and new A05 context are separate.

Reproduce: `python3 tools/release-01/stage-release.py exact-a10.zip site/city` with Node 22. Pages builds the city at /strata/city/ while retaining the legacy root and diagnostics. Actual same-artifact Chromium/Firefox smoke and existing A10 physical route must pass before Pages deploy. Merge and publication remain owner decisions; this draft does not publish. If the pinned Actions artifact expires, build fails closed and the last deployed Pages version remains; archive retention or fully pinned reproducible rebuild is required before indefinite maintenance. Rollback: revert this PR, retaining the existing prototype and all old data.

No public E1 or federation. Notes are signed locally, no independent replicas. Long traversal remains an open blocker for full acceptance. Do not mark backlog tasks complete solely because the early package builds.
