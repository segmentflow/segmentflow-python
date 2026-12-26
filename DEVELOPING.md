# Developing segmentflow (Python)

PyPI gets the `segmentflow` package (wheel and sdist); everything else here
stays in the repository. Development uses [uv](https://docs.astral.sh/uv/).

```bash
uv sync          # create .venv with the package and dev tools
uv run pytest    # tests
uv run mypy      # types of the hand-written wrapper
uv build         # dist/segmentflow-<version>-py3-none-any.whl and .tar.gz
```

## How the code is laid out

- `src/segmentflow/_generated/` is the API client that Fern generates from
  `fern/openapi.json`. Never edit it by hand.
- `src/segmentflow/_client.py`, `_conversations.py`, `_emails.py`,
  `_events.py`, `_forms.py`, `_journeys.py`, `_templates.py`, `_webhooks.py`,
  `_errors.py` and `__init__.py` are the hand-written wrapper customers use:
  the API key from `SEGMENTFLOW_API_KEY`, automatic idempotency keys on
  `emails.send`, `conversations.reply`, `forms.submit`, `events.track` and
  `journeys.trigger`, `emails.send_html`,
  `templates.upload` (which records the SDK as the upload's source), and
  `webhooks.verify`.

## Privacy requests and bulk deletion

`src/segmentflow/_privacy.py` keeps bulk deletion, export creation and download
link creation single-attempt. A duplicate export request can start a new
export once the first finishes. Never log or persist a private download URL.

## Webhooks

`src/segmentflow/_webhook_endpoints.py` wraps Fern's `webhook_endpoints` resource. Keep
automatic retries off for mutations. Repeating a rotation can invalidate the
previous secret, and repeating a test or replay can deliver twice. Keep
signature verification separate so receivers can use it without an API key.

`src/segmentflow/_webhooks.py` verifies Standard Webhooks signatures with the
standard library (`hmac`, `hashlib`, `base64`) and parses the event into
Fern's pydantic models, generated from the spec's `WebhookEvent` component: no
operation references that component, so `fern/openapi-overrides.yml` declares
a webhook (`x-fern-webhook`) whose payload it is, plus a discriminator on
`type`. A type this version has no model for parses as `UnknownWebhookEvent`,
so a new subscription never fails verification.

The tests use two fixtures in `tests/fixtures/` that
`./scripts/update-spec.sh` copies from the monorepo with the spec:

- `webhook-signature-vectors.json`, the API signer's own test vectors
  (`packages/node/shared/fixtures/`);
- `webhook-event-samples.json`, one sample of every event type
  (`packages/node/api-schemas/fixtures/`), the data a dashboard test event
  carries.

A test checks that every event type in `fern/openapi.json` has a model and a
sample, so a new event type in the spec fails the tests until both are
there.

## Update the API client

`fern/openapi.json` is a copy of Segmentflow's customer API spec, which the
segmentflow-ai monorepo generates from its API routes. When the API changes:

```bash
./scripts/update-spec.sh ~/git-projects/segmentflow-ai
```

That copies the spec and the webhook test fixtures, and regenerates `src/segmentflow/_generated` with Fern's
open-source generator in Docker (Docker and pnpm must be installed; no Fern
account is needed). `./scripts/generate.sh` regenerates without copying a new
spec.

Fern generates every operation without `x-fern-ignore: true` in
`fern/openapi-overrides.yml`, so each new operation in the spec needs an entry:
a group and method name, or `x-fern-ignore: true`.

`fern/openapi-overrides.yml` and `fern/openapi-overlay.yml` are the same as in
[segmentflow-node](https://github.com/segmentflow/segmentflow-node), so both
SDKs offer the same operations. Change them in both repositories together.

If generation stalls at "Executing generator", Docker is probably pulling the
generator image through Docker Desktop's credential helper, which can hang
waiting for the keychain. Pull the image once without it, then generate again:

```bash
mkdir -p /tmp/fern-docker && echo '{}' > /tmp/fern-docker/config.json
DOCKER_CONFIG=/tmp/fern-docker docker pull fernapi/fern-python-sdk:5.44.0
```

Fern's Python generator turns a property typed only as `null` into invalid
code. If the API adds one, give it a nullable type in
`fern/openapi-overrides.yml` in both SDKs. Remove the override once the API
specifies a concrete type.

## Try a real send

`uv run python scripts/smoke_send.py` sends one email and follows it to
`Sent`. Its environment variables are in the docstring at the top of the
script. Set `SEGMENTFLOW_BASE_URL` to try a local or staging API.

## Verify Profile personalization locally

Use two disposable test Profiles in a local Organization with mail capture
enabled. The Template should show the Profile Properties `vehicleModel` and
`recommendedService` with fallback text. Set `SEGMENTFLOW_BASE_URL` to
the local API, `SEGMENTFLOW_API_KEY` to a local key with `profiles:read`,
`profiles:write`, `emails:read` and `emails:write`, and supply `TEMPLATE_KEY`,
`SENDER_PROFILE_ID`, `SUBSCRIPTION_GROUP_ID`, `PROFILE_A_ID` and `PROFILE_B_ID`.
Run `uv run python scripts/smoke_profile_template.py`. Compare the three
captured emails with the expected values printed by the script.

## Release

1. Set `__version__` in `src/segmentflow/_version.py` (the package version is
   read from it) and merge to `main`.
2. Tag the release and push the tag:

   ```bash
   git tag v0.1.1 && git push origin v0.1.1
   ```

3. The Release workflow tests, builds and publishes to PyPI with trusted
   publishing (no token). Set it up once on PyPI: Account settings →
   Publishing → add a pending publisher for project `segmentflow`, owner
   `segmentflow`, repository `segmentflow-python`, workflow `release.yml`,
   environment `pypi`. PyPI allows this before the project exists, so the
   first release can come from the workflow too.

To publish by hand instead: `uv build`, then `uv publish` with a PyPI API
token.
