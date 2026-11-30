#!/usr/bin/env bash
# Regenerates src/segmentflow/_generated from fern/openapi.json with Fern's
# open-source Python generator in Docker. Needs Docker and pnpm (for the Fern
# CLI); needs no Fern account.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
generated_dir="$repo_root/src/segmentflow/_generated"

cd "$repo_root"
FERN_DISABLE_TELEMETRY=true pnpm dlx fern-api@5.230.4 generate \
  --local --group python --no-prompt --force

# Fern writes docs and tests for its own layout; README.md covers usage and
# tests/ holds this package's tests.
rm -rf "$generated_dir/README.md" "$generated_dir/CONTRIBUTING.md" \
  "$generated_dir/reference.md" "$generated_dir/tests" "$generated_dir/.fern"
