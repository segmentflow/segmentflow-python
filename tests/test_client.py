from __future__ import annotations

import asyncio
import json
import re
import typing

import httpx
import pytest

from segmentflow import (
    AsyncSegmentflowClient,
    BadRequestError,
    BrandKitInput,
    ConflictError,
    ForbiddenError,
    Mailbox,
    MailboxArrival,
    NotFoundError,
    RemoveProfileProperty,
    SegmentflowClient,
    SegmentflowError,
    SendingDomainDns,
    SetProfileProperty,
    TooManyRequestsError,
    UnauthorizedError,
    UnprocessableEntityError,
    __version__,
)

UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
# An EmailSend as the API returns it (the example in the API docs).
QUEUED: typing.Dict[str, typing.Any] = {
    "id": "018f7a35-1111-7111-8111-111111111111",
    "status": "Queued",
    "templateId": "2c2f9e13-7d0a-4b10-9f4b-35f6d96d7a70",
    "source": {"type": "template", "templateId": "2c2f9e13-7d0a-4b10-9f4b-35f6d96d7a70"},
    "frozenEmailInstanceId": "018f7a35-3333-7333-8333-333333333333",
    "senderProfileId": "018f7a35-4444-7444-8444-444444444444",
    "from": {"email": "receipts@example.com", "name": "Acme Receipts"},
    "replyTo": None,
    "subject": "Receipt for order 1042",
    "subscriptionGroupId": None,
    "profileId": "018f7a35-5555-7555-8555-555555555555",
    "to": {"email": "ada@example.com"},
    "cc": [],
    "messageId": None,
    "skippedReason": None,
    "failureReason": None,
    "failureMessage": None,
    "createdAt": "2026-05-29T00:00:00.000Z",
    "updatedAt": "2026-05-29T00:00:00.000Z",
}


class Recorder:
    """An httpx transport that answers with canned responses and keeps requests."""

    def __init__(self, *responses: httpx.Response) -> None:
        self.responses = list(responses)
        self.requests: typing.List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.responses.pop(0)

    def body(self, index: int) -> typing.Any:
        return json.loads(self.requests[index].content)


def queued(status: int = 202, body: typing.Any = None, **headers: str) -> httpx.Response:
    return httpx.Response(status, json=QUEUED if body is None else body, headers=headers)


def client(recorder: Recorder, **kwargs: typing.Any) -> SegmentflowClient:
    return SegmentflowClient(
        api_key="sf_test_key",
        httpx_client=httpx.Client(transport=httpx.MockTransport(recorder)),
        **kwargs,
    )


def test_send_posts_to_production_with_the_api_key_and_an_idempotency_key() -> None:
    recorder = Recorder(queued())

    sent = client(recorder).emails.send(
        template_id="018f7a35-2c2f-7e13-9b10-35f6d96d7a70",
        to={"email": "ada@example.com"},
        data={"order_number": "1042"},
    )

    assert sent.id == QUEUED["id"]
    request = recorder.requests[0]
    assert str(request.url) == "https://api.segmentflow.ai/api/v1/emails"
    assert request.method == "POST"
    assert request.headers["x-api-key"] == "sf_test_key"
    assert request.headers["x-segmentflow-sdk"] == f"python/{__version__}"
    assert UUID.match(request.headers["idempotency-key"])
    assert recorder.body(0) == {
        "templateId": "018f7a35-2c2f-7e13-9b10-35f6d96d7a70",
        "to": {"email": "ada@example.com"},
        "data": {"order_number": "1042"},
    }


def test_send_uses_the_callers_idempotency_key() -> None:
    recorder = Recorder(queued())

    client(recorder).emails.send(
        template_id="t", to={"email": "ada@example.com"}, idempotency_key="order-1042-receipt"
    )

    assert recorder.requests[0].headers["idempotency-key"] == "order-1042-receipt"


def test_each_send_gets_its_own_idempotency_key() -> None:
    recorder = Recorder(queued(), queued())
    segmentflow = client(recorder)

    segmentflow.emails.send(template_id="t", to={"email": "ada@example.com"})
    segmentflow.emails.send(template_id="t", to={"email": "ada@example.com"})

    keys = {request.headers["idempotency-key"] for request in recorder.requests}
    assert len(keys) == 2


def test_a_retried_send_keeps_its_idempotency_key_so_the_email_is_sent_once() -> None:
    recorder = Recorder(queued(503, {"error": "unavailable"}, **{"retry-after": "0"}), queued())

    sent = client(recorder).emails.send(template_id="t", to={"email": "ada@example.com"})

    assert sent.status == "Queued"
    assert len(recorder.requests) == 2
    first, second = (request.headers["idempotency-key"] for request in recorder.requests)
    assert UUID.match(first)
    assert second == first


def test_send_html_sends_rendered_content_with_the_envelope() -> None:
    recorder = Recorder(queued())

    client(recorder).emails.send_html(
        html="<p>Order 1042 is on its way</p>",
        text="Order 1042 is on its way",
        subject="Your order 1042",
        purpose="transactional",
        from_="Acme <orders@acme.example>",
        to={"email": "ada@example.com"},
        idempotency_key="order-1042-receipt",
    )

    assert recorder.body(0) == {
        "content": {
            "type": "rendered",
            "renderer": "jsx-email",
            "html": "<p>Order 1042 is on its way</p>",
            "text": "Order 1042 is on its way",
        },
        "subject": "Your order 1042",
        "purpose": "transactional",
        "from": "Acme <orders@acme.example>",
        "to": {"email": "ada@example.com"},
    }
    assert recorder.requests[0].headers["idempotency-key"] == "order-1042-receipt"


def test_batch_send_takes_plain_dicts() -> None:
    recorder = Recorder(queued(202, {"total": 0, "accepted": 0, "rejected": 0, "items": []}))

    client(recorder).emails.batch_send(
        defaults={"template_id": "t"},
        items=[{"idempotency_key": "digest-1", "to": {"email": "ada@example.com"}}],
    )

    assert str(recorder.requests[0].url) == "https://api.segmentflow.ai/api/v1/emails/batch"
    assert recorder.body(0) == {
        "defaults": {"templateId": "t"},
        "items": [{"idempotencyKey": "digest-1", "to": {"email": "ada@example.com"}}],
    }


def test_get_reads_an_email_send_by_id() -> None:
    recorder = Recorder(queued(200, {**QUEUED, "status": "Sent"}))

    email = client(recorder).emails.get(QUEUED["id"])

    assert email.status == "Sent"
    assert str(recorder.requests[0].url) == f"https://api.segmentflow.ai/api/v1/emails/{QUEUED['id']}"


def test_send_by_key_returns_the_uploaded_template_version_it_used() -> None:
    body = {
        **QUEUED,
        "source": {
            **QUEUED["source"],
            "uploadedVersion": {"id": "018f7a35-6666-7666-8666-666666666666", "version": 3, "renderer": "html"},
        },
    }
    recorder = Recorder(queued(202, body))

    sent = client(recorder).emails.send(
        template_key="order-shipped",
        from_="Acme <orders@example.com>",
        to={"email": "ada@example.com"},
        data={"firstName": "Ada", "orderNumber": 1042},
    )

    assert recorder.body(0)["templateKey"] == "order-shipped"
    assert recorder.body(0)["data"] == {"firstName": "Ada", "orderNumber": 1042}
    assert sent.source.type == "template"
    uploaded_version = getattr(sent.source, "uploaded_version")
    assert uploaded_version is not None
    assert uploaded_version.version == 3
    assert uploaded_version.renderer == "html"


def test_send_raises_unprocessable_entity_when_data_cant_fill_an_uploaded_template() -> None:
    problem = {
        "code": "missing_value",
        "path": "data.orderNumber",
        "variable": "orderNumber",
        "message": '"orderNumber" is required: send data.orderNumber, or give it a fallback when uploading.',
    }
    recorder = Recorder(
        queued(
            422,
            {
                "errorCode": "UPLOADED_TEMPLATE_DATA_INVALID",
                "message": "data can't fill the Uploaded Template.",
                "details": {"problems": [problem]},
            },
        )
    )

    with pytest.raises(UnprocessableEntityError) as raised:
        client(recorder).emails.send(
            template_key="order-shipped", from_="Acme <orders@example.com>", to={"email": "ada@example.com"}
        )

    assert raised.value.status_code == 422
    assert raised.value.body.error_code == "UPLOADED_TEMPLATE_DATA_INVALID"
    assert raised.value.body.details is not None
    assert raised.value.body.details.dict()["problems"] == [problem]
    assert len(recorder.requests) == 1  # a refused send is not retried


FORM_ID = "018f7a35-2222-7222-8222-222222222222"
ACCEPTED: typing.Dict[str, typing.Any] = {"status": "accepted", "message": "Check your inbox."}


def accepted(status: int = 202, body: typing.Any = None, **headers: str) -> httpx.Response:
    return httpx.Response(status, json=ACCEPTED if body is None else body, headers=headers)


def test_forms_submit_posts_the_sign_up_with_an_idempotency_key() -> None:
    recorder = Recorder(accepted())

    result = client(recorder).forms.submit(
        form_id=FORM_ID,
        email="ada@example.com",
        fields={"company": "Acme Motors"},
        consent_given=True,
        page_url="https://www.example.com/guide",
    )

    assert result.status == "accepted"
    assert result.message == "Check your inbox."
    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == f"https://api.segmentflow.ai/api/v1/forms/{FORM_ID}/submissions"
    assert request.headers["x-api-key"] == "sf_test_key"
    assert UUID.match(request.headers["idempotency-key"])
    assert recorder.body(0) == {
        "email": "ada@example.com",
        "fields": {"company": "Acme Motors"},
        "consentGiven": True,
        "pageUrl": "https://www.example.com/guide",
    }


def test_forms_submit_uses_the_callers_idempotency_key() -> None:
    recorder = Recorder(accepted())

    client(recorder).forms.submit(FORM_ID, email="ada@example.com", idempotency_key="signup-42")

    assert recorder.requests[0].headers["idempotency-key"] == "signup-42"


def test_a_retried_sign_up_keeps_its_idempotency_key() -> None:
    recorder = Recorder(accepted(503, {"error": "unavailable"}, **{"retry-after": "0"}), accepted())

    client(recorder).forms.submit(FORM_ID, email="ada@example.com")

    assert len(recorder.requests) == 2
    assert recorder.requests[1].headers["idempotency-key"] == recorder.requests[0].headers["idempotency-key"]


def test_forms_submit_raises_a_typed_error_for_an_unknown_form() -> None:
    recorder = Recorder(accepted(404, {"errorCode": "NOT_FOUND", "message": "Form not found or not published."}))

    with pytest.raises(NotFoundError):
        client(recorder, max_retries=0).forms.submit(FORM_ID, email="ada@example.com")


def test_the_async_client_submits_a_sign_up() -> None:
    recorder = Recorder(accepted())

    async def submit() -> str:
        segmentflow = AsyncSegmentflowClient(
            api_key="sf_test_key",
            httpx_client=httpx.AsyncClient(transport=httpx.MockTransport(recorder)),
        )
        result = await segmentflow.forms.submit(FORM_ID, email="ada@example.com")
        return result.status

    assert asyncio.run(submit()) == "accepted"
    assert UUID.match(recorder.requests[0].headers["idempotency-key"])


def test_api_errors_are_typed() -> None:
    recorder = Recorder(
        queued(401, {"errorCode": "INVALID_API_KEY", "message": "Invalid or revoked API key."}),
        queued(409, {"errorCode": "IDEMPOTENCY_KEY_REUSED", "message": "Use a new key."}),
        queued(429, {"error": {"code": "RATE_LIMITED"}}),
    )
    segmentflow = client(recorder, max_retries=0)

    with pytest.raises(UnauthorizedError) as unauthorized:
        segmentflow.emails.send(template_id="t", to={"email": "ada@example.com"})
    assert unauthorized.value.status_code == 401
    with pytest.raises(ConflictError):
        segmentflow.emails.send(template_id="t", to={"email": "ada@example.com"})
    with pytest.raises(TooManyRequestsError):
        segmentflow.emails.send(template_id="t", to={"email": "ada@example.com"})


def test_the_api_key_defaults_to_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEGMENTFLOW_API_KEY", "sf_env_key")
    recorder = Recorder(queued())
    segmentflow = SegmentflowClient(httpx_client=httpx.Client(transport=httpx.MockTransport(recorder)))

    segmentflow.emails.send(template_id="t", to={"email": "ada@example.com"})

    assert recorder.requests[0].headers["x-api-key"] == "sf_env_key"


def test_a_missing_api_key_fails_at_setup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEGMENTFLOW_API_KEY", raising=False)

    with pytest.raises(SegmentflowError, match="SEGMENTFLOW_API_KEY"):
        SegmentflowClient()


def test_the_async_client_sends_with_an_idempotency_key() -> None:
    recorder = Recorder(queued())

    async def send() -> str:
        segmentflow = AsyncSegmentflowClient(
            api_key="sf_test_key",
            httpx_client=httpx.AsyncClient(transport=httpx.MockTransport(recorder)),
        )
        sent = await segmentflow.emails.send_html(
            html="<p>Hi</p>", subject="Hi", purpose="transactional", to={"email": "ada@example.com"}
        )
        return sent.status

    assert asyncio.run(send()) == "Queued"
    request = recorder.requests[0]
    assert UUID.match(request.headers["idempotency-key"])
    assert recorder.body(0)["content"] == {"type": "rendered", "renderer": "jsx-email", "html": "<p>Hi</p>"}


PROFILE_ID = "018f7a35-3333-7333-8333-333333333333"
UPSERTED: typing.Dict[str, typing.Any] = {
    "profileId": PROFILE_ID,
    "created": True,
    "subscriptionStatus": "subscribed",
    "segment": {"id": "seg-1", "key": "trial-users", "created": True, "added": True},
}


def test_phone_only_profile_and_mixed_batch() -> None:
    saved = {**UPSERTED, "subscriptionStatus": "not_subscribed", "segment": None}
    phone = "+37255512345"
    recorder = Recorder(
        queued(200, saved),
        queued(200, {
            "results": [{"index": i, "status": "upserted", **saved} for i in range(3)],
            "summary": {"upserted": 3, "rejected": 0},
        }),
    )
    profiles = client(recorder).profiles
    result = profiles.upsert(phone=phone, external_customer_id="user_42")
    assert result.subscription_status == "not_subscribed"
    assert recorder.body(0) == {"phone": phone, "externalCustomerId": "user_42"}
    batch = profiles.batch_upsert(profiles=[
        {"phone": phone, "external_customer_id": "user_42"},
        {"email": "ada@example.com"},
        {"email": "pat@example.com", "phone": "+37255512346", "subscribed": False},
    ])
    assert batch.summary.upserted == 3
    assert recorder.body(1) == {"profiles": [
        {"phone": phone, "externalCustomerId": "user_42"},
        {"email": "ada@example.com"},
        {"email": "pat@example.com", "phone": "+37255512346", "subscribed": False},
    ]}


def test_async_phone_only_profile_and_first_email() -> None:
    phone = "+37255512345"
    email = "ada@example.com"
    contact = {
        "id": PROFILE_ID, "phone": phone, "email": None, "sources": [], "segments": [],
        "deliverySuppression": {"suppressed": False, "email": None}, "properties": {},
        "createdAt": QUEUED["createdAt"], "updatedAt": QUEUED["updatedAt"],
    }
    recorder = Recorder(
        queued(200, {**UPSERTED, "subscriptionStatus": "not_subscribed", "segment": None}),
        queued(200, contact),
        queued(200, {**contact, "email": email}),
    )

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            profiles = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http).profiles
            saved = await profiles.upsert(phone=phone)
            profile = await profiles.get(saved.profile_id)
            assert profile.email is None and profile.phone == phone
            assert profile.delivery_suppression.email is None
            assert (await profiles.update(profile.id, email=email)).email == email

    asyncio.run(run())
    assert recorder.body(0) == {"phone": phone}
    assert recorder.body(2) == {"email": email}


def test_profiles_upsert_pushes_one_of_your_apps_users() -> None:
    recorder = Recorder(httpx.Response(200, json=UPSERTED))

    result = client(recorder).profiles.upsert(
        email="ada@example.com",
        first_name="Ada",
        last_name="Lovelace",
        external_customer_id="user_42",
        segment="trial-users",
    )

    assert result.profile_id == PROFILE_ID
    assert result.created is True
    assert result.subscription_status == "subscribed"
    assert result.segment is not None and result.segment.key == "trial-users"
    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == "https://api.segmentflow.ai/api/v1/profiles/upsert"
    assert request.headers["x-api-key"] == "sf_test_key"
    assert recorder.body(0) == {
        "email": "ada@example.com",
        "firstName": "Ada",
        "lastName": "Lovelace",
        "externalCustomerId": "user_42",
        "segment": "trial-users",
    }


def test_profiles_upsert_sends_subscribed_and_start_journeys_when_set() -> None:
    recorder = Recorder(httpx.Response(200, json={**UPSERTED, "subscriptionStatus": "not_subscribed", "segment": None}))

    client(recorder).profiles.upsert(email="ada@example.com", subscribed=False, start_journeys=False)

    assert recorder.body(0) == {"email": "ada@example.com", "subscribed": False, "startJourneys": False}


def test_profiles_batch_upsert_takes_plain_dicts() -> None:
    recorder = Recorder(
        httpx.Response(
            200,
            json={
                "results": [
                    {"index": 0, "status": "upserted", **UPSERTED},
                    {
                        "index": 1,
                        "status": "rejected",
                        "code": "profile_erased",
                        "message": "This email address was erased from Segmentflow.",
                    },
                ],
                "summary": {"upserted": 1, "rejected": 1},
            },
        )
    )

    result = client(recorder).profiles.batch_upsert(
        profiles=[
            {"email": "ada@example.com", "first_name": "Ada", "start_journeys": False},
            {"email": "erased@example.com", "start_journeys": False},
        ]
    )

    assert result.summary.upserted == 1
    assert result.results[1].status == "rejected"
    assert str(recorder.requests[0].url) == "https://api.segmentflow.ai/api/v1/profiles/upsert/batch"
    assert recorder.body(0) == {
        "profiles": [
            {"email": "ada@example.com", "firstName": "Ada", "startJourneys": False},
            {"email": "erased@example.com", "startJourneys": False},
        ]
    }


def test_profiles_upsert_raises_a_typed_error_for_a_rule_based_segment() -> None:
    recorder = Recorder(
        httpx.Response(400, json={"errorCode": "BAD_REQUEST", "message": 'Segment "big-spenders" is a rule-based Segment.'})
    )

    with pytest.raises(BadRequestError):
        client(recorder, max_retries=0).profiles.upsert(email="ada@example.com", segment="big-spenders")


RECEIVED_ID = "018f7a35-2222-7222-8222-222222222222"
ATTACHMENT_ID = "018f7a35-3333-7333-8333-333333333333"
MAILBOX = {"id": "018f7a35-4444-7444-8444-444444444444", "name": "support", "displayName": "Support"}
# A ReceivedEmailSummary as the API returns it.
RECEIVED_SUMMARY: typing.Dict[str, typing.Any] = {
    "id": RECEIVED_ID,
    "arrivals": [{"mailbox": MAILBOX, "address": "support@acme.example", "tag": None}],
    "from": "ada@example.com",
    "fromName": "Ada Lovelace",
    "to": ["support@acme.example"],
    "cc": [],
    "receivedFor": ["support@acme.example"],
    "subject": "Where is my order?",
    "snippet": "Hi, order 1042 hasn't arrived yet.",
    "attachmentCount": 1,
    "receivedAt": "2026-12-06T10:00:00.000Z",
    "spam": False,
    "autoReply": False,
    "profileId": None,
}
ATTACHMENT: typing.Dict[str, typing.Any] = {
    "id": ATTACHMENT_ID,
    "filename": "receipt.pdf",
    "contentType": "application/pdf",
    "contentDisposition": "attachment",
    "contentId": None,
    "size": 2048,
    "downloadUrl": "https://files.example/receipt.pdf?signature=abc",
    "expiresAt": "2026-12-06T10:15:00.000Z",
}
RECEIVED_EMAIL: typing.Dict[str, typing.Any] = {
    **RECEIVED_SUMMARY,
    "replyTo": [],
    "sentAt": "2026-12-06T09:59:58.000Z",
    "internetMessageId": "<abc@example.com>",
    "text": "Hi, order 1042 hasn't arrived yet.",
    "html": None,
    "headers": [{"name": "Subject", "value": "Where is my order?"}],
    "authentication": {"spf": "pass", "dkim": "pass", "dmarc": "pass"},
    "spamVerdict": "pass",
    "virusVerdict": "pass",
    "answeredMessageId": QUEUED["id"],
    "repliesTo": {
        "messageId": QUEUED["id"],
        "source": {
            "type": "journey",
            "id": "018f7a35-5555-7555-8555-555555555555",
            "newsletterId": None,
            "name": "Order follow-up",
        },
    },
    "attachments": [{k: v for k, v in ATTACHMENT.items() if k not in ("downloadUrl", "expiresAt")}],
    "raw": {
        "downloadUrl": "https://files.example/original.eml?signature=abc",
        "expiresAt": "2026-12-06T10:15:00.000Z",
    },
    "replies": [],
}


def test_receiving_list_sends_filters_and_the_cursor() -> None:
    recorder = Recorder(httpx.Response(200, json={"data": [RECEIVED_SUMMARY], "nextCursor": "next-page"}))

    page = client(recorder).emails.receiving.list(
        mailbox_id=MAILBOX["id"], to="support@acme.example", limit=10, cursor="this-page"
    )

    assert page.data[0].subject == "Where is my order?"
    assert page.next_cursor == "next-page"
    url = recorder.requests[0].url
    assert url.path == "/api/v1/emails/receiving"
    assert url.params["mailboxId"] == MAILBOX["id"]
    assert isinstance(page.data[0].arrivals[0], MailboxArrival)
    assert page.data[0].arrivals[0].mailbox is not None
    assert page.data[0].arrivals[0].mailbox.name == "support"
    assert url.params["to"] == "support@acme.example"
    assert url.params["limit"] == "10"
    assert url.params["cursor"] == "this-page"
    assert recorder.requests[0].headers["x-api-key"] == "sf_test_key"


def test_receiving_get_reads_the_body_and_the_original_message_link() -> None:
    recorder = Recorder(httpx.Response(200, json=RECEIVED_EMAIL))

    email = client(recorder).emails.receiving.get(RECEIVED_ID, html_format="cid")

    assert email.text == "Hi, order 1042 hasn't arrived yet."
    assert email.answered_message_id == QUEUED["id"]
    assert email.replies_to is not None
    assert email.replies_to.message_id == email.answered_message_id
    assert email.replies_to.source is not None
    assert email.replies_to.source.type == "journey"
    assert email.authentication.dmarc == "pass"
    assert "original.eml" in email.raw.download_url
    url = recorder.requests[0].url
    assert url.path == f"/api/v1/emails/receiving/{RECEIVED_ID}"
    assert url.params["htmlFormat"] == "cid"


def test_receiving_delete_deletes_the_email() -> None:
    recorder = Recorder(httpx.Response(200, json={"id": RECEIVED_ID, "deleted": True}))

    client(recorder).emails.receiving.delete(RECEIVED_ID)

    assert recorder.requests[0].method == "DELETE"
    assert str(recorder.requests[0].url) == f"https://api.segmentflow.ai/api/v1/emails/receiving/{RECEIVED_ID}"


def test_receiving_attachments_come_with_short_lived_download_links() -> None:
    recorder = Recorder(
        httpx.Response(200, json={"data": [ATTACHMENT]}),
        httpx.Response(200, json=ATTACHMENT),
    )
    segmentflow = client(recorder)

    attachments = segmentflow.emails.receiving.attachments.list(RECEIVED_ID)
    one = segmentflow.emails.receiving.attachments.get(RECEIVED_ID, ATTACHMENT_ID)

    assert attachments.data[0].download_url == ATTACHMENT["downloadUrl"]
    assert one.filename == "receipt.pdf"
    base = f"https://api.segmentflow.ai/api/v1/emails/receiving/{RECEIVED_ID}/attachments"
    assert str(recorder.requests[0].url) == base
    assert str(recorder.requests[1].url) == f"{base}/{ATTACHMENT_ID}"


def test_receiving_domains_lists_where_the_store_receives() -> None:
    recorder = Recorder(
        httpx.Response(200, json={"data": [{"domain": "acme.inbound.example", "status": "verified"}]})
    )

    domains = client(recorder).emails.receiving.domains.list()

    assert domains.data[0].domain == "acme.inbound.example"
    assert str(recorder.requests[0].url) == "https://api.segmentflow.ai/api/v1/emails/receiving/domains"


def test_the_async_client_lists_received_emails() -> None:
    recorder = Recorder(httpx.Response(200, json={"data": [RECEIVED_SUMMARY], "nextCursor": None}))

    async def list_received() -> typing.Optional[str]:
        segmentflow = AsyncSegmentflowClient(
            api_key="sf_test_key",
            httpx_client=httpx.AsyncClient(transport=httpx.MockTransport(recorder)),
        )
        page = await segmentflow.emails.receiving.list()
        return page.data[0].from_

    assert asyncio.run(list_received()) == "ada@example.com"


SAVED_MAILBOX = {
    **MAILBOX,
    "inbox": False,
    "publicAddress": "support@example.com",
    "catchAll": False,
    "replyTemplateId": None,
    "createdAt": "2026-12-06T10:00:00.000Z",
    "updatedAt": "2026-12-06T10:00:00.000Z",
}


def test_creates_an_api_only_mailbox_and_reads_it_back() -> None:
    recorder = Recorder(
        httpx.Response(201, json=SAVED_MAILBOX),
        httpx.Response(200, json={"data": [SAVED_MAILBOX], "limit": 10}),
        httpx.Response(200, json=SAVED_MAILBOX),
    )
    mailboxes = client(recorder).mailboxes
    created = mailboxes.create(
        name="support", display_name="Support", public_address="support@example.com", inbox=False
    )
    page = mailboxes.list()
    detail = mailboxes.get(created.id)
    assert isinstance(detail, Mailbox)
    assert page.data == [detail]
    assert detail.inbox is False
    assert recorder.requests[0].headers["x-api-key"] == "sf_test_key"
    assert recorder.body(0) == {
        "name": "support", "displayName": "Support", "publicAddress": "support@example.com", "inbox": False
    }
    assert [(r.method, r.url.path) for r in recorder.requests] == [
        ("POST", "/api/v1/mailboxes"),
        ("GET", "/api/v1/mailboxes"),
        ("GET", f"/api/v1/mailboxes/{MAILBOX['id']}"),
    ]


def test_async_mailbox_update_clears_the_address_and_delete_uses_the_id() -> None:
    mailbox_id = MAILBOX["id"]
    patch = {"publicAddress": None, "inbox": True}
    recorder = Recorder(
        httpx.Response(200, json={**SAVED_MAILBOX, **patch}),
        httpx.Response(200, json={"id": mailbox_id, "deleted": True}),
    )

    async def update_and_delete() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            mailboxes = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http).mailboxes
            updated = await mailboxes.update(mailbox_id, public_address=None, inbox=True)
            assert updated.public_address is None
            assert updated.inbox is True
            assert (await mailboxes.delete(mailbox_id)).deleted is True

    asyncio.run(update_and_delete())
    path = f"/api/v1/mailboxes/{mailbox_id}"
    assert recorder.body(0) == patch
    assert [(r.method, r.url.path) for r in recorder.requests] == [("PATCH", path), ("DELETE", path)]


def test_sets_a_reply_design_and_goes_back_to_plain() -> None:
    mailbox_id = MAILBOX["id"]
    reply_template_id = "018f7a35-7777-7777-8777-777777777777"
    recorder = Recorder(
        httpx.Response(200, json={**SAVED_MAILBOX, "replyTemplateId": reply_template_id}),
        httpx.Response(200, json=SAVED_MAILBOX),
    )
    mailboxes = client(recorder).mailboxes
    assert mailboxes.update(mailbox_id, reply_template_id=reply_template_id).reply_template_id == reply_template_id
    assert mailboxes.update(mailbox_id, reply_template_id=None).reply_template_id is None
    assert recorder.body(0) == {"replyTemplateId": reply_template_id}
    assert recorder.body(1) == {"replyTemplateId": None}


def test_enables_receiving_and_lists_email_sender_profiles() -> None:
    domain_id = "018f7a35-6666-7666-8666-666666666666"
    domain = "mail.example.com"
    response = {
        "domainId": domain_id,
        "domain": domain,
        "status": "pending",
        "sendingDomainVerified": True,
        "mxRecord": {"type": "MX", "host": domain, "value": "mx.example.com", "priority": 10},
        "otherMxHosts": [],
        "requestedAt": "2026-12-06T10:00:00.000Z",
        "checkedAt": None,
        "error": None,
    }
    recorder = Recorder(httpx.Response(200, json=response), httpx.Response(200, json={"data": []}))
    segmentflow = client(recorder)
    receiving = segmentflow.domains.set_receiving(domain_id, enabled=True)
    assert receiving.mx_record.host == domain
    assert recorder.requests[0].method == "PUT"
    assert recorder.requests[0].url.path == f"/api/v1/domains/{domain_id}/receiving"
    assert recorder.body(0) == {"enabled": True}
    segmentflow.sender_profiles.list(channel="Email")
    assert recorder.requests[1].url.path == "/api/v1/sender-profiles"
    assert recorder.requests[1].url.params["channel"] == "Email"


DOMAIN_ID = "018f7a35-6666-7666-8666-666666666666"
DOMAIN_DNS = {
    "domainId": DOMAIN_ID,
    "domain": "mail.example.com",
    "zone": "example.com",
    "provider": {"name": "Cloudflare", "url": "https://dash.cloudflare.com/"},
    "dmarc": "missing",
    "records": [
        {
            "type": "MX",
            "name": "send.mail.example.com",
            "host": "send.mail",
            "value": "feedback-smtp.example.net",
            "priority": 10,
            "use": "mail_from",
            "required": True,
            "state": "different",
            "currentValues": ["10 mx.other.example"],
            "foundAt": None,
        },
        {
            "type": "TXT",
            "name": "_dmarc.mail.example.com",
            "host": "_dmarc.mail",
            "value": "v=DMARC1; p=none",
            "use": "dmarc",
            "required": False,
            "state": "missing",
            "currentValues": [],
            "foundAt": None,
        },
    ],
}


def test_check_dns_reads_what_is_left_to_set_up() -> None:
    recorder = Recorder(httpx.Response(200, json=DOMAIN_DNS))

    dns: SendingDomainDns = client(recorder).domains.check_dns(DOMAIN_ID)

    request = recorder.requests[0]
    assert request.method == "GET"
    assert str(request.url) == f"https://api.segmentflow.ai/api/v1/domains/{DOMAIN_ID}/dns-check"
    assert request.content == b""
    assert request.headers["x-api-key"] == "sf_test_key"
    assert dns.zone == "example.com"
    assert dns.provider is not None and dns.provider.name == "Cloudflare"
    mx, dmarc = dns.records
    assert (mx.state, mx.current_values, mx.priority) == ("different", ["10 mx.other.example"], 10)
    assert (dmarc.state, dmarc.required, dmarc.priority) == ("missing", False, None)


def test_check_dns_of_an_unknown_domain_raises_not_found() -> None:
    recorder = Recorder(httpx.Response(404, json={"errorCode": "NOT_FOUND", "message": "Domain not found"}))

    with pytest.raises(NotFoundError):
        client(recorder).domains.check_dns(DOMAIN_ID)
    assert len(recorder.requests) == 1


def test_the_async_client_checks_dns() -> None:
    recorder = Recorder(httpx.Response(200, json=DOMAIN_DNS))

    async def check() -> SendingDomainDns:
        segmentflow = AsyncSegmentflowClient(
            api_key="sf_test_key",
            httpx_client=httpx.AsyncClient(transport=httpx.MockTransport(recorder)),
        )
        return await segmentflow.domains.check_dns(DOMAIN_ID)

    assert asyncio.run(check()).domain_id == DOMAIN_ID


def test_a_domain_says_whether_it_can_send_and_why_not() -> None:
    ready = {
        "id": DOMAIN_ID,
        "domain": "mail.example.com",
        "senderProfileId": "018f7a35-7777-7777-8777-777777777777",
        "fromEmail": "hello@mail.example.com",
        "fromName": "Example",
        "replyTo": None,
        "status": "Verified",
        "dnsRecords": [],
        "lastVerifiedAt": "2026-12-22T10:00:00.000Z",
        "verificationError": None,
        "isCustomDomain": True,
        "isPrimary": True,
        "purpose": None,
        "warmingMode": "enabled",
        "canSend": True,
        "cannotSendReason": None,
        "createdAt": "2026-12-22T09:00:00.000Z",
        "updatedAt": "2026-12-22T10:00:00.000Z",
    }
    paused = {**ready, "canSend": False, "cannotSendReason": "paused"}
    recorder = Recorder(httpx.Response(200, json=ready), httpx.Response(200, json=paused))
    domains = client(recorder).domains

    can_send = domains.get(DOMAIN_ID)
    cannot_send = domains.get(DOMAIN_ID)

    assert recorder.requests[0].method == "GET"
    assert recorder.requests[0].url.path == f"/api/v1/domains/{DOMAIN_ID}"
    assert (can_send.can_send, can_send.cannot_send_reason) == (True, None)
    assert cannot_send.status == "Verified"
    assert (cannot_send.can_send, cannot_send.cannot_send_reason) == (False, "paused")


def test_brand_kit_crud_and_extraction_use_the_selected_kit() -> None:
    meta = {"id": "east", "name": "East", "slug": "east", "revision": 2, "isPrimary": False}
    summary = {
        "brandKitRevision": 2, "colorCount": 0, "hasLogo": False, "previewColors": [],
        "createdAt": QUEUED["createdAt"], "updatedAt": QUEUED["updatedAt"],
    }
    ok = {"success": True, "message": "OK"}
    kits = [{**summary, "id": "west", "slug": "west", "name": "West", "isPrimary": True}, {**summary, **meta}]
    recorder = Recorder(
        queued(201, {**ok, "brandId": "east", "slug": "east"}),
        queued(200, {**ok, "count": 2, "brandKits": kits}),
        queued(202, {**ok, "workflowId": "extract-east"}),
        queued(200, {"currentStep": "read", "completedSteps": 1, "totalSteps": 3,
                     "isComplete": False, "isFailed": True, "error": "Website unavailable"}),
        queued(200, {**ok, "brandMeta": meta, "brandKit": {"name": "East"}}),
        queued(200, {**ok, "brandMeta": {"id": "east", "revision": 3}}),
        queued(409, {"errorCode": "STALE_REVISION", "message": "Reload"}),
        queued(200, {**ok, "name": "East Store", "slug": "east-store"}),
        queued(200, ok),
    )
    brands = client(recorder, max_retries=0).brand_kits
    brand_id = brands.create(name="East").brand_id
    assert brand_id == "east"
    assert [kit.id for kit in brands.list().brand_kits] == ["west", brand_id]
    assert brands.extract(brand_id, website_url="https://east.example").workflow_id == "extract-east"
    progress = brands.extraction_progress(brand_id)
    assert progress.is_failed and progress.error == "Website unavailable"
    kit = brands.get(brand_id)
    assert kit.brand_meta and kit.brand_meta.revision == 2
    changes = BrandKitInput(company_name="East Co")
    updated = brands.update(brand_id, expected_revision=kit.brand_meta.revision, save_id="a", brand_kit=changes)
    assert updated.brand_meta and updated.brand_meta.revision == 3
    with pytest.raises(ConflictError):
        brands.update(brand_id, expected_revision=2, save_id="b", brand_kit=changes)
    assert brands.rename(brand_id, name="East Store").slug == "east-store"
    assert brands.delete(brand_id).success
    assert [f"{r.method} {r.url.path}" for r in recorder.requests] == [
        "POST /api/v1/brand-kit", "GET /api/v1/brand-kit",
        "POST /api/v1/brand-kit/east/extract", "GET /api/v1/brand-kit/east/extraction-progress",
        "GET /api/v1/brand-kit/east", "PUT /api/v1/brand-kit/east", "PUT /api/v1/brand-kit/east",
        "PATCH /api/v1/brand-kit/east", "DELETE /api/v1/brand-kit/east",
    ]
    assert recorder.body(0) == {"name": "East"}
    assert recorder.body(2) == {"websiteUrl": "https://east.example"}
    assert recorder.body(5) == {"expectedRevision": 2, "saveId": "a", "brandKit": {"companyName": "East Co"}}


def test_edit_and_read_stored_profile_properties() -> None:
    property_ids = {
        "vehicleModel": "018f7a35-2222-7222-8222-222222222222",
        "recommendedService": "018f7a35-6666-7666-8666-666666666666",
    }

    def profile(**values: str) -> dict[str, typing.Any]:
        return {
            "id": "person", "email": "sample@example.com", "sources": [], "segments": [],
            "deliverySuppression": {"suppressed": False, "email": "sample@example.com"},
            "createdAt": QUEUED["createdAt"], "updatedAt": QUEUED["updatedAt"],
            "properties": {
                property_ids[name]: {"name": name, "value": value, "source": "manual_edit"}
                for name, value in values.items()
            },
        }

    initial = profile(vehicleModel="RAV4", recommendedService="Tires")
    recorder = Recorder(
        queued(200, {"profileCount": 1, "profiles": [profile()]}),
        queued(200, {**profile(), "country": "US"}),
        queued(200, initial), queued(200, initial),
        queued(200, profile(vehicleModel="Camry")),
        queued(400, {"errorCode": "PROFILE_PROPERTY_NOT_EDITABLE", "message": "Protected"}),
        httpx.Response(204),
    )
    profiles = client(recorder).profiles
    profile_id = profiles.list(profile_ids=["person"]).profiles[0].id
    assert profiles.update(profile_id, country="US").country == "US"
    profiles.edit_properties(profile_id, changes=[
        SetProfileProperty(property_name="vehicleModel", value="RAV4", create_property=True),
        SetProfileProperty(property_name="recommendedService", value="Tires"),
    ])
    stored = profiles.get(profile_id)
    assert stored.properties[property_ids["recommendedService"]].value == "Tires"
    assert {entry.name: entry.value for entry in stored.properties.values()} == {
        "vehicleModel": "RAV4",
        "recommendedService": "Tires",
    }
    edited = profiles.edit_properties(profile_id, changes=[
        SetProfileProperty(property_name="vehicleModel", value="Camry"),
        RemoveProfileProperty(property_name="recommendedService"),
    ])
    assert {entry.name: entry.value for entry in edited.properties.values()} == {"vehicleModel": "Camry"}
    with pytest.raises(BadRequestError):
        profiles.edit_properties(profile_id, changes=[RemoveProfileProperty(property_name="email")])
    profiles.delete(profile_id, mode="remove")
    assert [f"{r.method} {r.url.path}" for r in recorder.requests] == [
        "POST /api/v1/profiles", "PATCH /api/v1/profiles/person", "PATCH /api/v1/profiles/person/properties",
        "GET /api/v1/profiles/person", "PATCH /api/v1/profiles/person/properties",
        "PATCH /api/v1/profiles/person/properties", "DELETE /api/v1/profiles/person",
    ]
    assert recorder.body(0) == {"profileIds": ["person"]}
    assert recorder.body(1) == {"country": "US"}
    assert recorder.body(2) == {"changes": [
        {"type": "set", "propertyName": "vehicleModel", "value": "RAV4", "createProperty": True},
        {"type": "set", "propertyName": "recommendedService", "value": "Tires"},
    ]}
    assert recorder.body(4)["changes"][1] == {"type": "remove", "propertyName": "recommendedService"}
    assert recorder.requests[-1].url.params["mode"] == "remove"


def test_generate_selects_a_template_and_only_previews_it() -> None:
    match = {
        "status": "matched", "templateId": "service", "templateKey": "service-follow-up",
        "subject": "Your service", "preheader": "Following up",
        "html": "<p>Your RAV4</p>", "text": "Your RAV4",
    }
    recorder = Recorder(queued(200, match), queued(200, {"status": "no_match"}))
    emails = client(recorder).emails
    preview = emails.generate(brand_kit_id="east", profile_id="person", context="Declined tires")
    assert preview.status != "no_match"
    assert preview.template_id == "service" and preview.template_key == "service-follow-up"
    assert preview.subject == match["subject"] and preview.preheader == match["preheader"]
    assert preview.html == match["html"] and preview.text == match["text"]
    declined = emails.generate(brand_kit_id="east", profile_id="person", context="Unrelated", mode="select")
    assert declined.status == "no_match"
    assert len(recorder.requests) == 2
    for request in recorder.requests:
        assert request.method == "POST" and request.url.path == "/api/v1/emails/generate"
        assert "idempotency-key" not in request.headers
    assert recorder.body(0) == {"brandKitId": "east", "profileId": "person", "context": "Declined tires"}
    assert recorder.body(1) == {"brandKitId": "east", "profileId": "person", "context": "Unrelated", "mode": "select"}


def test_generate_personal_message_is_opt_in() -> None:
    message = "Thanks for sharing your plans."
    match = {
        "status": "matched", "templateId": "service", "personalMessage": message,
        "subject": "Your visit", "preheader": "", "html": f"<p>{message}</p>", "text": message,
    }
    recorder = Recorder(queued(200, match))
    preview = client(recorder).emails.generate(
        brand_kit_id="east", profile_id="person", context="Needs a quote", personalize=True,
    )
    assert preview.status == "matched" and preview.personal_message == message
    assert recorder.body(0)["personalize"] is True
    assert len(recorder.requests) == 1


def test_async_generate_returns_no_match() -> None:
    recorder = Recorder(queued(200, {"status": "no_match"}))

    async def preview() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            sdk = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http)
            result = await sdk.emails.generate(brand_kit_id="east", profile_id="person", context="Other", personalize=True)
            assert result.status == "no_match"

    asyncio.run(preview())
    assert recorder.body(0)["personalize"] is True
    assert [r.url.path for r in recorder.requests] == ["/api/v1/emails/generate"]


DRAFT = {
    "status": "created",
    "subject": "Your service visit",
    "preheader": "A note about your car",
    "html": "<p>Hi Ada</p>",
    "text": "Hi Ada",
}


def test_create_retries_with_one_key_then_uses_a_fresh_key_for_a_new_preview() -> None:
    recorder = Recorder(
        queued(503, {"error": "unavailable"}, **{"retry-after": "0"}),
        queued(200, DRAFT),
        queued(200, DRAFT),
    )
    emails = client(recorder).emails
    result = emails.generate(
        brand_kit_id="east", profile_id="person", context="Tires",
        mode="create", action_url="https://acmeroasters.co/service",
    )
    assert result.subject == DRAFT["subject"] and result.preheader == DRAFT["preheader"]
    assert result.html == DRAFT["html"] and result.text == DRAFT["text"]
    assert result.status == "created" and not hasattr(result, "template_id")
    emails.generate(
        brand_kit_id="east", profile_id="person", context="Tires",
        mode="create", action_url="https://acmeroasters.co/service",
    )

    first, retry, fresh = (r.headers["idempotency-key"] for r in recorder.requests)
    assert UUID.match(first) and first == retry and first != fresh
    for i, request in enumerate(recorder.requests):
        assert request.method == "POST" and request.url.path == "/api/v1/emails/generate"
        assert request.extensions["timeout"]["read"] == 150
        assert recorder.body(i) == {
            "brandKitId": "east", "profileId": "person", "context": "Tires",
            "mode": "create", "actionUrl": "https://acmeroasters.co/service",
        }


def test_async_create_uses_explicit_options_and_returns_typed_preview() -> None:
    recorder = Recorder(queued(200, DRAFT), queued(200, DRAFT))

    async def preview() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            sdk = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http)
            result = await sdk.emails.generate(
                brand_kit_id="east", profile_id="person", context="Tires",
                mode="create", idempotency_key="draft-42", request_options={"timeout": 45},
            )
            assert result.subject == DRAFT["subject"]
            await sdk.emails.generate(
                brand_kit_id="east", profile_id="person", context="Tires", mode="create",
            )

    asyncio.run(preview())
    first, second = recorder.requests
    assert first.headers["idempotency-key"] == "draft-42"
    assert first.extensions["timeout"]["read"] == 45
    assert UUID.match(second.headers["idempotency-key"])
    assert recorder.body(0) == recorder.body(1) == {
        "brandKitId": "east", "profileId": "person", "context": "Tires", "mode": "create",
    }


@pytest.mark.parametrize("status, code, error", [
    (400, "BAD_REQUEST", BadRequestError),
    (403, "API_KEY_SCOPE_INSUFFICIENT", ForbiddenError),
    (403, "AI_ALLOWANCE_EXHAUSTED", ForbiddenError),
    (409, "IDEMPOTENCY_KEY_REUSED", ConflictError),
])
def test_create_propagates_errors_without_switching_modes(status: int, code: str, error: type[Exception]) -> None:
    recorder = Recorder(queued(status, {"errorCode": code, "message": "Denied"}))
    with pytest.raises(error) as raised:
        client(recorder).emails.generate(
            brand_kit_id="east", profile_id="person", context="Tires", mode="create",
            idempotency_key="draft-42", request_options={"max_retries": 0},
        )
    if isinstance(raised.value, ForbiddenError):
        assert raised.value.body.error_code == code
    assert len(recorder.requests) == 1 and recorder.body(0)["mode"] == "create"
    assert recorder.requests[0].headers["idempotency-key"] == "draft-42"
