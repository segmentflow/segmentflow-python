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
    ConflictError,
    NotFoundError,
    SegmentflowClient,
    SegmentflowError,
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


def test_templates_get_by_key_reads_the_template_path() -> None:
    recorder = Recorder(queued(200, {"id": "t1", "templateKey": "order-receipt"}))

    try:
        client(recorder).templates.get_by_key("order-receipt")
    except Exception:  # the canned body is not a full Template
        pass

    assert str(recorder.requests[0].url) == "https://api.segmentflow.ai/api/v1/templates/key/order-receipt"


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
    "repliesTo": None,
    "attachments": [{k: v for k, v in ATTACHMENT.items() if k not in ("downloadUrl", "expiresAt")}],
    "raw": {
        "downloadUrl": "https://files.example/original.eml?signature=abc",
        "expiresAt": "2026-12-06T10:15:00.000Z",
    },
    "replies": [],
}


def test_receiving_list_sends_filters_and_the_cursor() -> None:
    recorder = Recorder(httpx.Response(200, json={"data": [RECEIVED_SUMMARY], "nextCursor": "next-page"}))

    page = client(recorder).emails.receiving.list(mailbox_id=MAILBOX["id"], to="support@acme.example", limit=10, cursor="this-page")

    assert page.data[0].subject == "Where is my order?"
    assert page.next_cursor == "next-page"
    url = recorder.requests[0].url
    assert url.path == "/api/v1/emails/receiving"
    assert url.params["mailboxId"] == MAILBOX["id"]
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


def test_creates_an_api_only_mailbox() -> None:
    now = "2026-12-06T10:00:00.000Z"
    response = {**MAILBOX, "inbox": False, "publicAddress": None, "catchAll": False, "createdAt": now, "updatedAt": now}
    recorder = Recorder(httpx.Response(201, json=response))
    result = client(recorder).mailboxes.create(name="support", display_name="Support", inbox=False)
    assert result.inbox is False
    assert recorder.requests[0].method == "POST"
    assert recorder.requests[0].url.path == "/api/v1/mailboxes"
    assert recorder.body(0) == {"name": "support", "displayName": "Support", "inbox": False}
