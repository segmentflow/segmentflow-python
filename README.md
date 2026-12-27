# segmentflow

Send email, Form sign-ups, your app's users and your store's products and
orders from your server with [SegmentFlow.ai](https://segmentflow.ai), start
Journeys, and verify the webhooks it sends you.

```bash
pip install segmentflow
```

Needs Python 3.10 or later. Use it on your server only: an API Key can send
email as your Organization, so it must never reach a browser or a mobile app.

## Set up

1. In the Segmentflow dashboard, verify a Sending Domain and add a Sender
   Profile (Data & Integrations → Integrations → Sending domain). Every send
   names its sender with `from_`, the Sender Profile's From Email.
2. Create an API Key (Settings → API Keys → Create API Key) with purpose
   **Unified API** and store it as `SEGMENTFLOW_API_KEY`. Only Organization
   owners and admins can create keys. Give it the scopes for what you call:
   `emails:write` for sending, `emails:read` for checking delivery,
   `forms:write` for `forms.submit` and `events:write` for events and orders.
   Brand Kits, Templates, Profiles, catalog products, Journeys and
   Conversations each have read and write scopes, such as `brand-kit:write`,
   `templates:write`, `profiles:write`, `catalog-products:write`,
   `journeys:write` and `conversations:write`.

```python
from segmentflow import SegmentflowClient

segmentflow = SegmentflowClient()  # reads SEGMENTFLOW_API_KEY
```

## Send with a saved Template

Design the email in the dashboard, then send it by its id: the last part of
its editor address, `dashboard.segmentflow.ai/templates/email/<id>`. A Template
created with a stable key can use `template_key` instead. Profile details such
as first name fill in from the recipient's Profile; values for this one send go
in `data`, which the Template reads as `/data/<name>`.

```python
sent = segmentflow.emails.send(
    template_id="018f7a35-2c2f-7e13-9b10-35f6d96d7a70",
    from_="Acme <orders@acme.com>",
    to={"email": "ada@example.com"},
    data={"order_number": "1042", "total": "49.00"},
    idempotency_key="order-1042-receipt",
)
```

`from_` (the API's `from`) must exactly match the From Email of a Sender
Profile on a verified Sending Domain; pass `sender_profile_id` instead if you
prefer. Segmentflow doesn't fall back to a sender saved on the Template, so a
send with neither fails with a `400`.

## Manage a Brand Kit and editable Templates

Create the kit once and save its ID. Start extraction for that specific kit.
Poll `extraction_progress` while it runs. Starting extraction again creates
a new job.

```python
from time import sleep
from uuid import uuid4

kit = segmentflow.brand_kits.create(name="East Motors")
if not kit.brand_id:
    raise RuntimeError(kit.message)
segmentflow.brand_kits.extract(kit.brand_id, website_url="https://east.example")
for _ in range(30):
    progress = segmentflow.brand_kits.extraction_progress(kit.brand_id)
    if progress.is_failed:
        raise RuntimeError(progress.error or "Extraction failed")
    if progress.is_complete:
        break
    sleep(2)
else:
    raise TimeoutError("Check extraction progress again later")

template = segmentflow.templates.create(
    type="Email", name="Service follow-up", purpose="Promotional",
    key="east-service", brand_kit_id=kit.brand_id,
)
saved = segmentflow.templates.get_by_key("east-service")
segmentflow.templates.update(
    saved.id, name="East service follow-up",
    expected_revision=saved.content_revision, save_id=str(uuid4()),
)
```

Finish the email in the dashboard editor or pass an editable email
`definition` to `templates.create` or `templates.update`. A revision
conflict raises `ConflictError`. Read the latest version and review the
change before saving again. Use `templates.delete` for unused Templates.

`brand_kits` also offers `list`, `get`, `rename`, `update` and `delete`.
To replace the kit, pass a `BrandKitInput` as `brand_kit`, the revision
from `brand_kits.get(brand_id).brand_meta.revision` as `expected_revision`
and a unique `save_id`.

## Upload public assets and check jobs

With SDK 0.17.0 or later, use `assets:write` to publish marketing files.
Keep the upload URL private and use the returned headers for the PUT.
Use the final `asset.url` in an email. Never publish customer files here.

```python
from pathlib import Path
import httpx

data = Path("hero.png").read_bytes()
upload = segmentflow.assets.request_upload(
    filename="hero.png", content_type="image/png", size=len(data),
)
httpx.put(upload.upload_url, headers=upload.headers, content=data).raise_for_status()
asset = segmentflow.assets.finalize(
    upload.asset_id, alt_text="Our spring collection",
).asset
```

To analyze an image, call `job = segmentflow.assets.enrich(asset.id)`.
This can use AI Credits. Check the job with `background-jobs:read` and
`segmentflow.background_jobs.status(job.workflow_id)`.

Create a separate copy of an editable Template.

```python
from segmentflow import DuplicateTemplatesRequestBody

copy = segmentflow.templates.duplicate(
    saved.id, request=DuplicateTemplatesRequestBody(name="Reminder copy"),
)
```

Use `templates.assign_template_group`, `archive` and `unarchive` to manage it.
`brand_kits.set_default` selects a kit, `clear` removes its settings and
`extract_from_website` starts extraction without an explicit kit ID.

## Personalize and preview a saved Template

Find a person with `profiles.list` or use a Profile ID you already have.
Read and edit their stored properties with `profiles.get` and
`profiles.edit_properties`. Set `create_property=True` to create a missing
property. Manual edits take precedence over later imports and syncs.

```python
from segmentflow import RemoveProfileProperty, SetProfileProperty

segmentflow.profiles.edit_properties(profile_id, changes=[
    SetProfileProperty(property_name="vehicleModel", value="RAV4", create_property=True),
    SetProfileProperty(property_name="recommendedService", value="Tires", create_property=True),
])
profile = segmentflow.profiles.get(profile_id)
# The response is keyed by property ID. Look up values by name.
values = {entry.name: entry.value for entry in profile.properties.values()}
print(values["vehicleModel"])

preview = segmentflow.emails.generate(
    brand_kit_id=kit.brand_id,
    profile_id=profile.id,
    context="Customer deferred tires and asked for a written quote to review tonight.",
    personalize=True,
)
if preview.status == "matched":
    print(preview.template_id, preview.subject, preview.preheader, preview.text)
else:
    print("No matching Template")
```

By default, `emails.generate` selects a saved Template for free. It renders
the Template with the Profile and returns HTML and plain text for review.
It never sends an email. It requires `brand-kit:read`,
`templates:read` and `profiles:read`. Use `emails.send` separately to send
the selected Template.

For one personalized paragraph, insert a **Send data** field named
`ai.personalMessage` once in the Template body and set its fallback text.
With personalization enabled, a match includes `preview.personal_message` when
generation succeeds. Otherwise the template keeps its fallback. Previewing
does not save the message to the Profile or Template.

To clear one value, use `changes=[RemoveProfileProperty(property_name="recommendedService")]`.
For a person's language or country, use `profiles.update`. To delete a Profile,
choose the mode carefully. `mode="remove"` lets people sign up again and
preserves unsubscribes. The default `mode="erase"` permanently blocks the
email address.

## Privacy requests and bulk deletion

Available in SDK 0.19.0 or later.

Use an owner or admin's API key with `privacy-requests:write` to request an
export and `privacy-requests:read` to check its status and get a private link.
Pass a Profile ID or an email address, never both. Check again later if the
request is pending or running. Links expire in five minutes.

```python
export = segmentflow.privacy_requests.create_export(profile_id=profile_id)
current = segmentflow.privacy_requests.get(export.request.id)
if current.status == "ready":
    link = segmentflow.privacy_requests.create_download_link(current.id)
    # Deliver link.url privately to the verified requester.
page = segmentflow.privacy_requests.list(limit=20)
```

To delete 1–500 Profiles with `profiles:write`, call `profiles.batch_delete(ids=ids, mode="remove")`.
Omitting the mode defaults to `erase`, which permanently blocks the addresses.
The SDK disables retries for batch deletion and export mutations.

## Create and review a new email

Explicit `create` mode works without a saved Template. Add
`email-generation:write` to the read permissions above. Each successful
creation costs one AI Credit. Keep personal details out of the brief.
Segmentflow fills in Profile values when rendering the preview. The optional
booking link must be a real public HTTPS URL without credentials.

```python
draft = segmentflow.emails.generate(
    brand_kit_id=kit.brand_id,
    profile_id=profile.id,
    context="Invite the customer to book tire replacement.",
    mode="create",
    action_url=booking_url,
    idempotency_key="visit-42-preview-1",
)
print(draft.subject, draft.preheader, draft.text)
```

A `created` result has no Template ID. Generation never saves a Template or
sends email. The SDK creates a key automatically for each call and reuses it
on retries. To retry across calls, pass the same key with identical input.
Use a fresh key for a new draft. A reused key with different input returns
a conflict. A 403 response can mean a missing permission
(`API_KEY_SCOPE_INSUFFICIENT`) or insufficient credits
(`AI_ALLOWANCE_EXHAUSTED`). Errors never switch modes.

After approval, send the reviewed content separately with `emails:write`,
a verified sender, a marketing Subscription Group and a distinct send key.

```python
from segmentflow import SendEmailsRequestContent

segmentflow.emails.send(
    profile_id=profile.id,
    sender_profile_id=sender_profile_id,
    subscription_group_id=subscription_group_id,
    purpose="marketing",
    subject=draft.subject,
    content=SendEmailsRequestContent(
        type="rendered", renderer="jsx-email", html=draft.html, text=draft.text,
    ),
    idempotency_key="visit-42-send",
)
```

## Send your own HTML

Render the email however you like (Jinja, Django templates, MJML) and send the
result:

```python
segmentflow.emails.send_html(
    html=render_to_string("emails/receipt.html", {"order": order}),
    text=f"Thanks! Order {order.number} is on its way.",  # optional
    subject=f"Your order {order.number}",
    purpose="transactional",
    from_="Acme <orders@acme.com>",
    to={"email": "ada@example.com"},
)
```

`purpose` is `"transactional"` for receipts, password resets and other email a
person expects. `"marketing"` and `"newsletter"` need a `subscription_group_id`,
and Segmentflow adds the unsubscribe footer for you. `from_` must be a sender
on a verified Sending Domain.

## Upload your HTML as a Template

Instead of sending the whole HTML every time, upload it once, for example on
every deploy, and send it by its Template Key. Segmentflow saves it as an
**Uploaded Template**: Members see it in the dashboard with an "Uploaded"
label, can preview it and send themselves a test, but can't edit it.

Mark each value a send fills in with a `{{data.<path>}}` placeholder, such as
`{{data.orderNumber}}` or `{{data.order.total}}`. Each send replaces it with
that value from `data`, HTML-escaped. `variables` gives a placeholder a
`fallback` for sends that leave it out (without one, it is required), a
`sample` for previews and test emails, and `sensitive` for values such as
password-reset links that Segmentflow shouldn't keep.

```python
uploaded = segmentflow.templates.upload(
    "order-shipped",
    name="Order shipped",
    purpose="Transactional",
    subject="Order {{data.orderNumber}} is on its way",
    html=render_to_string(
        "emails/order_shipped.html",
        {"first_name": "{{data.firstName}}", "order_number": "{{data.orderNumber}}"},
    ),
    variables={
        "firstName": {"fallback": "there", "sample": "Ada"},
        "orderNumber": {"sample": "1042"},
    },
    file_name="templates/emails/order_shipped.html",
)
print(uploaded.result)  # "created", "updated" or "unchanged"
```

Uploading the same key again adds a version, or changes nothing when the
HTML is the same, so it is safe to run on every deploy. Leave `text` out and
each send builds the plain text from the filled HTML. Then send it like any
Template:

```python
segmentflow.emails.send(
    template_key="order-shipped",
    from_="Acme <orders@acme.com>",
    to={"email": "ada@example.com"},
    data={"firstName": "Ada", "orderNumber": "1042"},
)
```

`purpose` is `"Transactional"`, `"Promotional"` or `"Newsletter"`. Sends of a
Promotional or Newsletter Template need a `subscription_group_id` and get
Segmentflow's unsubscribe footer.

A send whose `data` can't fill the Template (a required variable is missing,
a link variable gets a value that isn't an https, http, mailto or tel link, or
a value is an object or a list) raises `UnprocessableEntityError` with the
code `UPLOADED_TEMPLATE_DATA_INVALID`; `error.body.details` lists every
problem under `problems`. Nothing is sent.

Placeholders hold one value each: emails with lists or conditions that depend
on the recipient are rendered per send with `send_html` instead.

## Async

```python
from segmentflow import AsyncSegmentflowClient

segmentflow = AsyncSegmentflowClient()

async def send_receipt(email: str) -> None:
    await segmentflow.emails.send(
        template_id="...", from_="Acme <orders@acme.com>", to={"email": email}
    )
```

## Check what happened

`send` returns straight away with status `Queued`. Read the status later with
the id:

```python
email = segmentflow.emails.get(sent.id)
# email.status: Queued | Processing | Sent | Failed | Skipped | DeliveryUnknown
# email.skipped_reason, for example ProfileSuppressed or ProfileUnsubscribed
```

## Never send twice

Every `send` carries an idempotency key. If you pass none, the SDK creates one,
so its own retries (two by default) never send a second email. Pass your own
key, such as `"order-1042-receipt"`, to stay safe when your job restarts too:
Segmentflow returns the first send instead of sending again. Reusing a key with
different content fails with a `ConflictError`.

## Sign a visitor up to a Form

`forms.submit` sends a sign-up from your own form to a published Segmentflow
Form, as if the visitor had filled in the Form on your site: Segmentflow
creates or updates their Profile, adds them to the Form's Segment and starts its
Journeys, such as the email that delivers a lead magnet. `form_id` is the
Form's ID, on the Form's page in the Segmentflow dashboard: open the Form, then
its **Connect your form** screen.

```python
import os

result = segmentflow.forms.submit(
    form_id=os.environ["SEGMENTFLOW_FORM_ID"],
    email="ada@example.com",
    fields={"company": "Acme Motors"},  # the Form's other fields, by name
    consent_given=True,
    page_url="https://www.example.com/guide",
    idempotency_key=f"signup-{signup.id}",  # optional
)
# result.message: the Form's success message; result.redirect_url when it redirects
```

Like `emails.send`, every call carries an idempotency key, so a retry never
signs the visitor up twice.

## Add your app's users

With SDK 0.20.0 or later, call `profiles.upsert` with an email address, a phone number with its country code,
or both. Include a stable `external_customer_id` from the first call so a retry
can find the same person. Batches can mix all three kinds of contact.

```python
result = segmentflow.profiles.upsert(
    email="ada@example.com",
    first_name="Ada",
    last_name="Lovelace",
    external_customer_id="user_42",  # optional: your app's user ID
    segment="trial-users",  # optional: a list, created the first time
)
# result.profile_id, result.created, result.subscription_status
```

For a phone-only Profile, reading the Profile returns `None` for email.
Saving a number grants no texting permission and creates no email subscription.
Omit `subscribed=True` when there is no email. A phone-only push for a number
already on file without a matching customer ID returns HTTP 409 or
`identity_conflict` for that batch item.

```python
saved = segmentflow.profiles.upsert(phone="+37255512345", external_customer_id="user_43")

# Add the first email later without subscribing the contact.
segmentflow.profiles.update(saved.profile_id, email="sam@example.com")
```

An upsert with an email subscribes the contact to the Newsletter subscription
group unless you pass `subscribed=False`. An existing opt-out stays in effect.
Adding them to `segment` starts its Journeys. To add the users you already have, send up
to 100 at a time with `start_journeys=False`:

```python
result = segmentflow.profiles.batch_upsert(
    profiles=[
        {"email": user.email, "first_name": user.first_name, "start_journeys": False}
        for user in users[:100]
    ]
)
# result.results: one per person, "upserted" or "rejected" with a code
```

## Send your store's products and orders

For a store that isn't on Shopify or WooCommerce. `catalog_products` and
`events` require SDK version 0.13.0 or later. Send each product under your own
product ID; sending the same ID again updates it. Each call sends the whole
product: fields you leave out are cleared.

```python
segmentflow.catalog_products.upsert(
    "8812345",  # your product ID
    title="Red mug",
    price="27.50",
    currency="EUR",
    product_url="https://shop.example.com/products/red-mug",
    image_url="https://cdn.shop.example.com/red-mug.jpg",
)
segmentflow.catalog_products.archive("8812340")
```

`catalog_products.batch_upsert` and `batch_archive` take up to 100 products.
Then send each order once it is paid, with the same product IDs:

```python
result = segmentflow.events.track_order_transaction(
    request={
        "type": "order",
        "source": "my-shop",  # your store's name, the same every time
        "order_id": "1001",
        "occurred_at": "2026-11-20T10:00:00Z",
        "currency": "EUR",
        "totals": {"total": 59.9},
        "customer": {"email": "alex@example.com"},
        "line_items": [
            {"product_id": "8812345", "title": "Red mug", "quantity": 2, "unit_price": 27.5},
        ],
    }
)
# result.outcome: created | updated | unchanged
```

`source` and `order_id` identify the order, so sending it again updates it and
you need no idempotency key. For a refund, send `"type": "refund"` with a
`refund_id`. `events.batch_track_order_transactions` takes up to 100 orders and
refunds as `transactions`; mark past ones `"historical": True` so they never
start a Journey. Each gets its own result, `accepted` or `rejected`.

`catalog_products.list_unmatched_order_items` shows ordered items that match no
product. `catalog_products.list` and `get` read the catalog, and `enrich` and
`batch_enrich` fill in thin product details with AI. **Enriching is paid:**
each call costs 1 AI Credit, for one product or a batch of up to 10.

## Track events and start Journeys

`events` and `journeys` require SDK version 0.13.0 or later. `events.track`
records something a known customer did, and starts the Journeys that listen for
it. The Profile must already exist.

```python
segmentflow.events.track(
    event="trial.started",
    profile={"external_customer_id": "user_42"},
    data={"seats": 3},  # the Journey's emails read it as /event/seats
    idempotency_key="trial.started:user_42",  # optional
)
```

`journeys.trigger` starts one Journey for one Profile, by the Journey's key:

```python
started = segmentflow.journeys.trigger(
    "onboarding",
    profile={"profile_id": profile_id},  # from profiles.upsert
    variables={"plan": "Pro"},
    idempotency_key="onboarding:user_42",  # optional
)
enrollment = segmentflow.journey_enrollments.get(started.enrollment_id)
# enrollment.status: queued | running | completed | failed | exited
```

Like `emails.send`, both carry an idempotency key on every call, so a retry
never records the event or starts the Journey twice.

## Broadcasts, Segments and Subscription Groups

These methods require version 0.16.0 or later.

Preview a saved audience and create an unscheduled draft from a Template.
Use `segments:read`, `subscription-groups:read`, `broadcasts:write` and
`broadcasts:read` for this example.

```python
saved = segmentflow.segments.get("vip")
count = segmentflow.segments.preview("vip")
groups = segmentflow.subscription_groups.list()
draft = segmentflow.broadcasts.create(segment_id=saved.id, template_key="product-launch")
status = segmentflow.broadcasts.get(draft.id)
stats = segmentflow.broadcasts.stats(draft.id)
```

To send immediately, include `send=True`, `from_` and `topic_id`. Add `scheduled_at`
to schedule instead. Use a configured sender and the intended email group's
ID. An AI assistant key can only draft. Broadcast creation has no idempotency
key and never retries automatically. Check the dashboard before repeating a
request that timed out.

Use `subscription_groups.get` to read one group. With
`subscription-groups:write`, use `create`, `update` and `delete` on the same
client. Hide a group with subscribers to preserve their choices. To see one
Profile's subscriptions, use `profiles.get_subscriptions` with `profiles:read`.

## Many emails at once

`emails.batch_send` takes up to 100 independent sends. Each item has its own
recipient, `data` and `idempotency_key`.

```python
segmentflow.emails.batch_send(
    defaults={"template_id": "...", "from_": "Acme <news@acme.com>"},
    items=[
        {
            "idempotency_key": f"digest-2026-48-{user.id}",
            "to": {"email": user.email},
            "data": {"unread": user.unread_count},
        }
        for user in users
    ],
)
```

## Manage webhook endpoints

Available in SDK 0.18.0 or later.

Reading endpoints and deliveries needs `webhooks:read`. Changes, tests and
resends need `webhooks:write` and an owner or admin's key.

```python
hooks = segmentflow.webhook_endpoints
endpoint = hooks.create(url="https://example.com/events", event_types=["email.bounced"])
# Save endpoint.secret in your secret manager before testing.
result = hooks.test(endpoint.id, event_type="email.bounced")
failures = hooks.list_deliveries(endpoint.id, status="failed")
```

Use `list`, `get`, `update` and `delete` to manage endpoints. Pass the current
`expected_revision` on updates. `rotate_secret` returns the new secret and
`previous_secret_expires_at`. Inspect attempts with `get_delivery`, replay one
with `resend_delivery` or queue failures with `resend_failed(endpoint.id, since=since)`
using a timezone-aware datetime. The async client has the same methods.

Keep secrets, delivery payloads and receiver responses out of logs. A resend
keeps the event ID. Deduplicate by that ID. The SDK never automatically
retries webhook mutations, including secret rotation.

## Receive webhooks

Segmentflow POSTs an event to your Webhook Endpoint when something happens,
such as `form.submitted`, `email.bounced` or `profile.unsubscribed`. Add an
endpoint in the dashboard (Settings → Webhooks) and store its signing secret
(`whsec_...`) as `SEGMENTFLOW_WEBHOOK_SECRET`.

`segmentflow.webhooks.verify` checks the request's signature and timestamp and
returns the typed event. Pass the raw body exactly as received, before any
JSON parsing. It is synchronous, uses the standard library only and needs no
API key.

```python
import segmentflow
from flask import Flask, request
from segmentflow import WebhookEvent_EmailBounced, WebhookEvent_FormSubmitted

app = Flask(__name__)


@app.post("/webhooks/segmentflow")
def segmentflow_webhook():
    try:
        event = segmentflow.webhooks.verify(request.get_data(), request.headers)
    except segmentflow.WebhookVerificationError as error:
        app.logger.warning("Rejected webhook: %s", error.reason)
        return "", 400

    if isinstance(event, WebhookEvent_FormSubmitted):
        add_lead(event.data.profile.email, event.data.fields)
    elif isinstance(event, WebhookEvent_EmailBounced):
        flag_address(event.data.profile.email, event.data.bounce_type)
    return "", 204
```

The raw body is `request.body` in Django and `await request.body()` in
FastAPI; pass `request.headers` in each. A client you already have works too:
`client.webhooks.verify(payload, headers)`.

- **Errors:** `WebhookVerificationError.reason` is `missing_header`,
  `invalid_signature`, `timestamp_too_old`, `timestamp_in_future` or
  `invalid_payload`. Answer `400` and log it.
- **Timestamps:** a request signed more than 5 minutes before or after your
  server's clock is refused, so a captured request can't be replayed later.
- **Rotating the secret:** for 24 hours each request is signed with the new and
  the old secret. Pass both, `secret=[new_secret, old_secret]`, or just the new
  one.
- **Duplicates and order:** a retried event keeps its `id`; use it to skip
  events you've handled. Events can arrive out of order; compare
  `occurred_at`.
- **Types:** each event is a pydantic model, such as
  `WebhookEvent_FormSubmitted`; `WebhookEvent` is their union, and `event.type`
  holds the type name. An event type newer than your SDK version still
  verifies, as an `UnknownWebhookEvent` with `type` and a `data` dict: ignore
  types you don't handle.

## Check a Sending Domain's DNS

`domains.check_dns` requires SDK version 0.12.0 or later. It looks up the
domain's DNS now and answers which records are left to add, without starting
verification.

```python
dns = client.domains.check_dns(domain.id)
print(dns.zone, dns.provider.name if dns.provider else None)
for record in dns.records:
    print(record.type, record.host or record.name, record.value, record.state)
```

Each record's `state` is `found`, `missing`, `different`, `misplaced` or
`unknown`. `different` means its name has another value: check what uses it
before you change it. `found` means the record is in DNS; the domain is ready
once its own `status` is `Verified` and [`can_send`](#check-that-a-domain-can-send)
is true. The API key needs `domains:read`. For a script that adds the records
at your DNS provider, see the
[sending domain guide](https://segmentflow.ai/docs/sending-domain#add-the-records-with-cloudflare).

## Check that a domain can send

A verified domain can still be stopped from sending. From SDK version 0.14.0,
every Sending Domain has `can_send`, and `cannot_send_reason` with the first thing
that stops it.

```python
domain = client.domains.get(domain_id)
if not domain.can_send:
    print(f"{domain.domain} can't send: {domain.cannot_send_reason}")
```

The reasons are `not_verified` (its DNS records aren't verified), `no_sender`
(no Sender Profile uses it), `paused` (its warm-up is paused) and
`under_review` (SegmentFlow.ai is reviewing your account; emails sent through
the API meanwhile are skipped). Daily limits, plan limits and consent aren't
part of the answer.

## Set up Mailboxes

Mailboxes and receiving email require SDK version 0.8.0 or later.

Use a verified Sending Domain you own. On a domain dedicated to receiving
email, call `domains.set_receiving(id, enabled=True)`
and add the returned `mx_record` in DNS. Then call
`domains.verify_receiving(id)` to check it. Changing MX records can
redirect all mail for a domain. If you already use a mail provider, see the
[forwarding guide](https://segmentflow.ai/docs/receiving#forward-an-address-you-already-have).

Create a mailbox once. It works on every receiving domain in your organization.
Only addresses that match a mailbox receive mail. Set `inbox=False` for a
mailbox your app reads through the API and webhooks. It stays out of the
dashboard inbox.

```python
mailbox = client.mailboxes.create(
    name="reply", display_name="Order replies", inbox=False
)
```

Use `mailboxes.list` and `mailboxes.get` to read mailboxes, `mailboxes.update`
to change one, and `mailboxes.delete` to remove one while keeping saved mail.
Use `domains` to manage sending domains and `sender_profiles` for sender
profiles. API keys need the matching read or write scope for each resource
(`mailboxes`, `domains`, or `sender-profiles`). For example, creating a mailbox
requires `mailboxes:write` and a key created by an owner or admin.

Reply Designs require SDK version 0.9.0 or later. Replies a Member writes in
the dashboard go out plain, like a mail app's, until you give the mailbox a
Reply Design: set `reply_template_id` to one of your Support
Reply Templates. Set it to `None` to go back to plain. An archived template
sends plain.

```python
client.mailboxes.update(mailbox.id, reply_template_id="<template id>")
```

## Read email you receive

Saved mail has no automatic expiry. Listen for the `email.received` webhook or
filter incoming mail by mailbox ID. For mail sent to `reply+Order42@mail.example.com`,
the tag is `Order42`. The webhook includes each arrival in `event.data.mailboxes`.
The API returns the same details in `arrivals`. An arrival's `mailbox` can be
`None` after deletion.

```python
page = client.emails.receiving.list(mailbox_id=mailbox.id, limit=20)
for email in page.data:
    for arrival in email.arrivals:
        if arrival.mailbox and arrival.mailbox.id == mailbox.id:
            print(email.id, arrival.address, arrival.tag)
# Pass page.next_cursor as cursor= for the next page; None means no more.
# Pass spam="exclude" to leave out spam, or spam="only" to see just spam.
```

Read one email with its text and HTML bodies, headers and authentication
results. `event.data.received_email_id` in an `email.received` webhook is the
id to pass:

```python
email = client.emails.receiving.get(event.data.received_email_id)
print(email.text or email.html)
# email.authentication.spf / dkim / dmarc: pass | fail | gray | ...
# email.raw.download_url: the original message (.eml), for 15 minutes
```

Use `email.answered_message_id` for the ID of the
message this email answers. `email.replies_to` now returns a structured match or
`None`. Its optional `source` identifies the broadcast, newsletter issue, or
journey. On the webhook, `event.data.replies_to` remains an optional message ID.
Receiving domains no longer have a `kind` field. Use `domain` and `status`.
The API also retired the `RECEIVING_NOT_AVAILABLE` error code.

Download attachments through short-lived links (15 minutes); ask again for a
fresh link:

```python
import httpx

for attachment in client.emails.receiving.attachments.list(email.id).data:
    content = httpx.get(attachment.download_url).content
    save_file(attachment.filename or attachment.id, content)
```

`client.emails.receiving.delete(id)` deletes a received email and its files, and
`client.emails.receiving.domains.list()` shows the domains you receive at and
whether each one is receiving. Received email is personal data: the API key
needs the `received-emails:read` scope, and `received-emails:write` to delete.

## Answer email you receive

To answer a customer from the Mailbox they wrote to, use
[`conversations.reply`](#read-and-answer-conversations). To choose the
template, sender and recipients yourself, send your own email:

Pass `in_reply_to` with a received email's id to send your answer in the same
thread: Segmentflow sets `In-Reply-To` and `References` from the email you're
answering. You still choose the recipients. An unknown or deleted id raises
`UnprocessableEntityError`.

A FastAPI endpoint that answers each `email.received` webhook:

```python
from fastapi import FastAPI, Request, Response
from segmentflow import SegmentflowClient, WebhookEvent_EmailReceived, verify_webhook

app = FastAPI()
client = SegmentflowClient()


@app.post("/webhooks/segmentflow")
async def segmentflow_webhook(request: Request) -> Response:
    event = verify_webhook(await request.body(), request.headers)
    if isinstance(event, WebhookEvent_EmailReceived) and not (event.data.spam or event.data.auto_reply):
        email = client.emails.receiving.get(event.data.received_email_id)
        client.emails.send(
            template_key="support-reply",
            to={"email": email.from_},
            in_reply_to=email.id,
            data={"question": email.text or ""},
        )
    return Response(status_code=204)
```

The same with Flask:

```python
from flask import Flask, request
from segmentflow import SegmentflowClient, WebhookEvent_EmailReceived, verify_webhook

app = Flask(__name__)
client = SegmentflowClient()


@app.post("/webhooks/segmentflow")
def segmentflow_webhook():
    event = verify_webhook(request.get_data(), request.headers)
    if isinstance(event, WebhookEvent_EmailReceived) and not (event.data.spam or event.data.auto_reply):
        email = client.emails.receiving.get(event.data.received_email_id)
        client.emails.send(template_key="support-reply", to={"email": email.from_}, in_reply_to=email.id)
    return "", 204
```

Catch `WebhookVerificationError` and answer `400`, as in
[Receive webhooks](#receive-webhooks). In an `async` FastAPI app, use
`AsyncSegmentflowClient` and `await` its calls. Skip spam and automatic
replies, such as out-of-office messages, so two auto-responders don't answer
each other.

## Read and answer Conversations

`conversations` requires SDK version 0.15.0 or later. A Conversation is one
email thread in one of your Mailboxes, with the customer's emails and your
replies, as your team sees it in the dashboard's Inbox. Each
`email.received` webhook names it in `event.data.mailboxes[].conversation_id`.
Events recorded before the field was added don't have it.

A Flask endpoint that reads the Conversation and answers it:

```python
from flask import Flask, request
from segmentflow import (
    ConflictError,
    SegmentflowClient,
    UnprocessableEntityError,
    WebhookEvent_EmailReceived,
    verify_webhook,
)

app = Flask(__name__)
client = SegmentflowClient()


@app.post("/webhooks/segmentflow")
def segmentflow_webhook():
    event = verify_webhook(request.get_data(), request.headers)
    if not isinstance(event, WebhookEvent_EmailReceived) or event.test:
        return "", 204
    # Never answer spam, or an automatic reply such as an out-of-office message.
    if event.data.spam or event.data.auto_reply:
        return "", 204

    conversation_id = next(
        (box.conversation_id for box in event.data.mailboxes if box.conversation_id), None
    )
    if not conversation_id:
        return "", 204

    # Done means nobody waits for an answer: your team replied, for example.
    conversation = client.conversations.get(conversation_id)
    if conversation.spam or conversation.status == "done":
        return "", 204

    # `auto_reply` is false for bulk mail, such as a newsletter. This header shows it.
    email_id = event.data.received_email_id
    headers = next((item.headers for item in conversation.emails if item.id == email_id), [])
    precedence = next((h.value for h in headers if h.name.lower() == "precedence"), "")
    if precedence.strip().lower() in ("bulk", "junk", "list"):
        return "", 204

    try:
        client.conversations.reply(
            conversation_id,
            text=write_answer(conversation),
            answers_email_id=email_id,
            idempotency_key=f"reply-{email_id}",
        )
    except ConflictError:
        pass  # The customer has written again, or this email already has its answer.
    except UnprocessableEntityError as error:
        # It can't be answered. Log why: it may be something to fix, such as a domain.
        reason = getattr(error.body.details, "reason", None)
        app.logger.warning("No reply to Conversation %s: %s", conversation_id, reason)
    return "", 204
```

`reply` sends plain text from the Mailbox's own address, in the same thread,
and moves the Conversation to Done. You can't set the recipient, the sender or
the subject. With `answers_email_id`, the email you read, it raises
`ConflictError` and sends nothing when the customer has written again since.
A Conversation that can't be answered raises `UnprocessableEntityError`, with
the cause in `error.body.details.reason`, such as `spam` or `auto_reply`. The
example logs it and answers `204`, so the webhook isn't sent again; the
Conversation keeps its status in the Inbox. Watch for `domain_not_verified`:
verify the domain, then answer the Conversation from the Inbox.

Like `emails.send`, every call carries an idempotency key. Pass your own, as
above, so a repeated webhook doesn't answer the customer twice.

```python
page = client.conversations.list(status="needs_reply")
# Pass page.next_cursor as cursor= for the next page; None means no more.
client.conversations.update(conversation_id, status="done")
```

`update` also takes `spam` and `read`. What you don't pass stays as it is.
`list` leaves out spam unless you pass `spam="include"` or `"only"`. Reading
needs the `conversations:read` scope; `update` and `reply` need
`conversations:write`.

## Errors

Failed requests raise a typed error, such as `BadRequestError` or
`TooManyRequestsError`, each with `status_code` and `body`.

```python
from segmentflow import TooManyRequestsError

try:
    segmentflow.emails.send(
        template_id="...", from_="Acme <hello@acme.com>", to={"email": email}
    )
except TooManyRequestsError:
    ...  # The daily sending limit or warming capacity is used up; try later.
```

## Options

```python
SegmentflowClient(
    api_key="...",  # defaults to SEGMENTFLOW_API_KEY
    timeout=30,
    max_retries=2,
)
```

Guides: <https://segmentflow.ai/docs/sdks>. API reference:
<https://segmentflow.ai/docs/api-reference/overview>. The TypeScript SDK is
[`@segmentflow/node`](https://www.npmjs.com/package/@segmentflow/node).
