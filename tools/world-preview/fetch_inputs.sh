#!/usr/bin/env bash
# Exact archives; release fallback for durable publication after owner review.
set -euo pipefail
out="$1"
mkdir -p "$out"
repo=Vasysik/strata
if gh release view world-preview-004-inputs -R "$repo" >/dev/null 2>&1; then
  gh release download world-preview-004-inputs -R "$repo" -p world.zip -p route.zip -p render.zip -D "$out"
else
  gh api "repos/$repo/actions/artifacts/15550447795/zip" > "$out/world.zip"
  gh api "repos/$repo/actions/artifacts/15551618915/zip" > "$out/route.zip"
  gh api "repos/$repo/actions/artifacts/15544121212/zip" > "$out/render.zip"
fi
# stage.py verifies the exact ZIP digests before using any input.
