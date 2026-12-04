#!/usr/bin/env bash
# Copies Segmentflow's customer API spec from a segmentflow-ai checkout into
# fern/openapi.json, then regenerates src/segmentflow/_generated. Also copies
# the webhook fixtures the tests use: the API's signing test vectors and one
# sample of every Webhook Event type.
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
fixtures="$repo_root/tests/fixtures"
cp "$1/packages/node/shared/fixtures/webhook-signature-vectors.json" "$fixtures/"
cp "$1/packages/node/api-schemas/fixtures/webhook-event-samples.json" "$fixtures/"
bash "$repo_root/scripts/generate.sh"
echo "Spec updated and client regenerated. Review the diff, then run: uv run pytest"
