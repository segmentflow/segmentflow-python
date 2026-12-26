# Agent guide: segmentflow (Python)

This is the public Python SDK for sending email with Segmentflow, published
to PyPI as `segmentflow`. Its sibling is the TypeScript SDK,
`segmentflow/segmentflow-node`. The API itself and its customer spec live in
the private `segmentflow/segmentflow-main` repository (`segmentflow-ai`
checkout), whose `segmentflow-sdks` skill covers the full workflow.
`DEVELOPING.md` has every command.

## Rules

- **Never edit `src/segmentflow/_generated/`.** It is Fern output. Change
  `fern/openapi-overrides.yml` or `fern/openapi-overlay.yml` and run
  `./scripts/generate.sh`, or refresh the spec with
  `./scripts/update-spec.sh ~/git-projects/segmentflow-ai`. Regenerating on a
  clean tree must produce no diff.
- **Generate locally only.** Fern's open-source generator in Docker, pinned in
  `fern/generators.yml` (CLI `5.254.0`, generator `5.44.0`). No Fern account,
  no hosted generation or dashboard, no `sdk-config.yml` migration.
- **Keep the TypeScript SDK in step.** `fern/openapi-overrides.yml` and
  `fern/openapi-overlay.yml` are identical in both repositories; change them
  together, with the same operation names.
- **The hand-written wrapper is `_broadcasts.py`, `src/segmentflow/_client.py`,
  `_conversations.py`, `_emails.py`, `_events.py`, `_forms.py`,
  `_journeys.py`, `_templates.py`, `_webhooks.py`, `_errors.py` and
  `__init__.py`.** Keep: API key from `SEGMENTFLOW_API_KEY`,
  an idempotency key on every send, `conversations.reply`, Form sign-up,
  `events.track` and `journeys.trigger`, `emails.send_html`, `templates.upload` with the SDK as
  the default source, sync and async clients, and `webhooks.verify` on the
  standard library only (no new dependency).
- Broadcast creation has no idempotency key. Keep automatic retries disabled
  for this operation, including scheduled sends.
- **Before committing:** `uv run pytest && uv run mypy && uv build`. The
  package needs Python 3.10+ (on 3.9, Fern's serializer can't read pydantic's
  type hints). Responses are validated with pydantic, so test fixtures need
  complete response bodies.
- **This repository is public.** Never commit API keys (even revoked ones),
  tokens, local paths or personal emails; scan the diff before pushing.
- **Release only when the user asks.** Set `__version__` in
  `src/segmentflow/_version.py`, commit `release: X.Y.Z`, push `main`, then
  `git tag vX.Y.Z && git push origin vX.Y.Z`. The Release workflow publishes
  to PyPI with trusted publishing; check `https://pypi.org/project/segmentflow/`
  afterwards.
- **Docs** are at `https://segmentflow.ai/docs` (built from
  `segmentflow-main`'s `docs/mintlify`). Update `sdks.mdx`, `emails.mdx`,
  `templates.mdx` and `forms.mdx` there when the SDK surface changes.
- Commits here use `git commit --no-verify` only because a global git template
  adds a `pre-commit` stub that errors when the tool is missing; this
  repository has no pre-commit config.
