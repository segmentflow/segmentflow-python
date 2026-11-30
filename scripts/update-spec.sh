#!/usr/bin/env bash
# Copies Segmentflow's customer API spec from a segmentflow-ai checkout into
# fern/openapi.json, then regenerates src/segmentflow/_generated.
#   ./scripts/update-spec.sh ~/git-projects/segmentflow-ai
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "Usage: ./scripts/update-spec.sh <path to the segmentflow-ai checkout>" >&2
  exit 1
fi

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
spec="$1/docs/mintlify/api-reference/openapi.json"

if [ ! -f "$spec" ]; then
  echo "No customer spec at $spec" >&2
  exit 1
fi

cp "$spec" "$repo_root/fern/openapi.json"
bash "$repo_root/scripts/generate.sh"
echo "Spec updated and client regenerated. Review the diff, then run: uv run pytest"
