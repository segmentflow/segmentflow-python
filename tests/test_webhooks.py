"""
webhooks.verify against the API's own signing vectors and one sample of every
Webhook Event type. Both fixtures are copied from the segmentflow-ai monorepo
by scripts/update-spec.sh.
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import pathlib
import re
import typing

import pytest

import segmentflow
from segmentflow import (
    AsyncSegmentflowClient,
    SegmentflowClient,
    SegmentflowError,
    UnknownWebhookEvent,
    WebhookEvent,
    WebhookEvent_EmailBounced,
    WebhookEvent_FormSubmitted,
    WebhookVerificationError,
    verify_webhook,
    webhooks,
)

ROOT = pathlib.Path(__file__).parent.parent
FIXTURES = pathlib.Path(__file__).parent / "fixtures"
VECTORS: typing.Dict[str, typing.Any] = json.loads(
    (FIXTURES / "webhook-signature-vectors.json").read_text(encoding="utf-8")
)
SAMPLES: typing.List[typing.Dict[str, typing.Any]] = json.loads(
    (FIXTURES / "webhook-event-samples.json").read_text(encoding="utf-8")
)
SIGNED: typing.Dict[str, typing.Any] = next(
    vector for vector in VECTORS["signing"] if vector["name"] == "form.submitted envelope"
)


def sign(secret: str, webhook_id: str, timestamp: int, body: str) -> str:
    """Signs like the API does, so a test can sign any body."""
    key = base64.b64decode(secret.removeprefix("whsec_"))
    mac = hmac.new(key, f"{webhook_id}.{timestamp}.{body}".encode(), hashlib.sha256).digest()
    return "v1," + base64.b64encode(mac).decode()


def headers_of(signature: str, timestamp: typing.Any = None, webhook_id: typing.Optional[str] = None) -> typing.Dict[str, str]:
    return {
        "webhook-id": webhook_id or SIGNED["id"],
        "webhook-timestamp": str(SIGNED["timestamp"] if timestamp is None else timestamp),
        "webhook-signature": signature,
    }


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> typing.Callable[[int], None]:
    def set_now(seconds: int) -> None:
        monkeypatch.setattr("segmentflow._webhooks._now", lambda: float(seconds))

    set_now(SIGNED["timestamp"])
    return set_now


@pytest.fixture(autouse=True)
def no_env_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEGMENTFLOW_WEBHOOK_SECRET", raising=False)


@pytest.mark.parametrize("vector", VECTORS["verification"], ids=lambda vector: vector["name"])
def test_verification_vectors(vector: typing.Dict[str, typing.Any], clock: typing.Callable[[int], None]) -> None:
    clock(vector["nowSeconds"])
    if vector["expected"]["ok"]:
        event = verify_webhook(vector["body"], vector["headers"], secret=vector["secrets"])
        assert event.id == json.loads(vector["body"])["id"]
        assert event.type == "form.submitted"
    else:
        with pytest.raises(WebhookVerificationError) as error:
            verify_webhook(vector["body"], vector["headers"], secret=vector["secrets"])
        assert error.value.reason == vector["expected"]["reason"]


@pytest.mark.parametrize("vector", VECTORS["signing"], ids=lambda vector: vector["name"])
def test_signing_vectors(vector: typing.Dict[str, typing.Any]) -> None:
    assert sign(vector["secret"], vector["id"], vector["timestamp"], vector["body"]) == vector["signature"]


def test_takes_str_bytes_bytearray_and_memoryview(clock: typing.Callable[[int], None]) -> None:
    raw = SIGNED["body"].encode()
    for payload in (SIGNED["body"], raw, bytearray(raw), memoryview(raw)):
        event = verify_webhook(payload, headers_of(SIGNED["signature"]), secret=SIGNED["secret"])
        assert event.type == "form.submitted"


def test_header_names_match_in_any_case(clock: typing.Callable[[int], None]) -> None:
    headers = {
        "Webhook-Id": SIGNED["id"],
        "WEBHOOK-TIMESTAMP": str(SIGNED["timestamp"]),
        "webhook-signature": SIGNED["signature"],
    }
    assert verify_webhook(SIGNED["body"], headers, secret=SIGNED["secret"]).id == SIGNED["id"]


def test_reads_the_secret_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, clock: typing.Callable[[int], None]
) -> None:
    monkeypatch.setenv("SEGMENTFLOW_WEBHOOK_SECRET", SIGNED["secret"])
    assert segmentflow.webhooks.verify(SIGNED["body"], headers_of(SIGNED["signature"])).type == "form.submitted"


def test_refuses_to_run_without_a_valid_secret() -> None:
    with pytest.raises(SegmentflowError, match="SEGMENTFLOW_WEBHOOK_SECRET"):
        verify_webhook(SIGNED["body"], headers_of(SIGNED["signature"]))
    with pytest.raises(SegmentflowError, match="whsec_"):
        verify_webhook(SIGNED["body"], headers_of(SIGNED["signature"]), secret="whsec_not base64!")


def test_refuses_a_parsed_body() -> None:
    with pytest.raises(TypeError, match="raw request body"):
        verify_webhook(json.loads(SIGNED["body"]), headers_of(SIGNED["signature"]), secret=SIGNED["secret"])


def test_a_timestamp_that_is_not_a_number_is_an_invalid_signature() -> None:
    with pytest.raises(WebhookVerificationError) as error:
        verify_webhook(SIGNED["body"], headers_of(SIGNED["signature"], timestamp="soon"), secret=SIGNED["secret"])
    assert error.value.reason == "invalid_signature"


@pytest.mark.parametrize(
    "body",
    [
        "not json",
        '{"hello":"world"}',
        "[]",
        # A known type with data that doesn't match its schema.
        json.dumps({**SAMPLES[0], "data": {"unexpected": True}}),
    ],
)
def test_rejects_signed_bodies_that_are_not_events(body: str, clock: typing.Callable[[int], None]) -> None:
    signature = sign(SIGNED["secret"], SIGNED["id"], SIGNED["timestamp"], body)
    with pytest.raises(WebhookVerificationError) as error:
        verify_webhook(body, headers_of(signature), secret=SIGNED["secret"])
    assert error.value.reason == "invalid_payload"


def normalized(value: typing.Any) -> typing.Any:
    """JSON values with every timestamp as a datetime, as the models hold them."""
    if isinstance(value, dict):
        return {key: normalized(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalized(item) for item in value]
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+Z", value):
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


def spec_event_types() -> typing.List[str]:
    spec = json.loads((ROOT / "fern" / "openapi.json").read_text(encoding="utf-8"))
    schemas = spec["components"]["schemas"]
    return sorted(
        value
        for member in schemas["WebhookEvent"]["oneOf"]
        for value in schemas[member["$ref"].split("/")[-1]]["properties"]["type"]["enum"]
    )


def test_every_event_in_the_spec_has_a_model_and_a_sample() -> None:
    types = spec_event_types()
    assert types
    assert sorted(segmentflow.KNOWN_WEBHOOK_EVENT_TYPES) == types
    assert sorted(sample["type"] for sample in SAMPLES) == types


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda sample: sample["type"])
def test_parses_every_event_type(sample: typing.Dict[str, typing.Any], clock: typing.Callable[[int], None]) -> None:
    body = json.dumps(sample)
    signature = sign(SIGNED["secret"], sample["id"], SIGNED["timestamp"], body)

    event = webhooks.verify(body, headers_of(signature, webhook_id=sample["id"]), secret=SIGNED["secret"])

    assert not isinstance(event, UnknownWebhookEvent)
    assert event.type == sample["type"]
    assert event.id == sample["id"]
    assert event.test is True
    assert normalized(event.dict(by_alias=True)["data"]) == normalized(sample["data"])


def test_narrows_to_each_events_data(clock: typing.Callable[[int], None]) -> None:
    by_type = {sample["type"]: sample for sample in SAMPLES}
    for event_type in ("form.submitted", "email.bounced"):
        body = json.dumps(by_type[event_type])
        signature = sign(SIGNED["secret"], SIGNED["id"], SIGNED["timestamp"], body)
        event = verify_webhook(body, headers_of(signature), secret=SIGNED["secret"])

        if isinstance(event, WebhookEvent_FormSubmitted):
            assert event.data.profile.email == by_type[event_type]["data"]["profile"]["email"]
        elif isinstance(event, WebhookEvent_EmailBounced):
            assert event.data.bounce_type == by_type[event_type]["data"]["bounceType"]
        else:
            pytest.fail(f"{event_type} parsed as {type(event).__name__}")


def test_an_event_type_newer_than_the_sdk_still_verifies(clock: typing.Callable[[int], None]) -> None:
    body = json.dumps({**SAMPLES[0], "type": "order.placed", "data": {"orderId": "1001"}})
    signature = sign(SIGNED["secret"], SIGNED["id"], SIGNED["timestamp"], body)

    event = verify_webhook(body, headers_of(signature), secret=SIGNED["secret"])

    assert isinstance(event, UnknownWebhookEvent)
    assert event.type == "order.placed"
    assert event.data == {"orderId": "1001"}
    assert event.organization_id == SAMPLES[0]["organizationId"]


def test_is_a_method_on_both_clients(clock: typing.Callable[[int], None]) -> None:
    for client in (SegmentflowClient(api_key="test-key"), AsyncSegmentflowClient(api_key="test-key")):
        event: typing.Union[WebhookEvent, UnknownWebhookEvent] = client.webhooks.verify(
            SIGNED["body"], headers_of(SIGNED["signature"]), secret=SIGNED["secret"]
        )
        assert event.type == "form.submitted"


def test_email_received_names_the_conversation(clock: typing.Callable[[int], None]) -> None:
    from segmentflow import WebhookEvent_EmailReceived

    sample = next(sample for sample in SAMPLES if sample["type"] == "email.received")
    # An event recorded before the field was added has no conversationId.
    earlier = json.loads(json.dumps(sample))
    for mailbox in earlier["data"]["mailboxes"]:
        del mailbox["conversationId"]

    ids: typing.List[typing.Optional[str]] = []
    for event_sample in (sample, earlier):
        body = json.dumps(event_sample)
        signature = sign(SIGNED["secret"], sample["id"], SIGNED["timestamp"], body)
        event = verify_webhook(body, headers_of(signature, webhook_id=sample["id"]), secret=SIGNED["secret"])
        assert isinstance(event, WebhookEvent_EmailReceived)
        ids.append(event.data.mailboxes[0].conversation_id)

    assert ids == ["00000000-0000-4000-8000-000000000504", None]


def test_answers_email_received_with_in_reply_to(clock: typing.Callable[[int], None]) -> None:
    import httpx

    from segmentflow import WebhookEvent_EmailReceived

    sample = next(sample for sample in SAMPLES if sample["type"] == "email.received")
    body = json.dumps(sample)
    signature = sign(SIGNED["secret"], sample["id"], SIGNED["timestamp"], body)
    event = verify_webhook(body, headers_of(signature, webhook_id=sample["id"]), secret=SIGNED["secret"])
    assert isinstance(event, WebhookEvent_EmailReceived)
    assert event.data.mailboxes[0].tag == "order-1042"
    assert event.data.mailboxes[0].mailbox is not None
    assert event.data.mailboxes[0].mailbox.name == "reply"
    received_id = event.data.received_email_id

    received = {
        "id": received_id,
        "from": event.data.from_,
        "fromName": None,
        "to": event.data.to,
        "cc": [],
        "receivedFor": event.data.received_for,
        "arrivals": sample["data"]["mailboxes"],
        "subject": event.data.subject,
        "snippet": "Where is my order?",
        "attachmentCount": 0,
        "receivedAt": "2026-12-06T10:00:00.000Z",
        "spam": False,
        "autoReply": False,
        "profileId": None,
        "replyTo": [],
        "sentAt": None,
        "internetMessageId": event.data.internet_message_id,
        "text": "Where is my order?",
        "html": None,
        "headers": [],
        "authentication": {"spf": "pass", "dkim": "pass", "dmarc": "pass"},
        "spamVerdict": "pass",
        "virusVerdict": "pass",
        "answeredMessageId": None,
        "repliesTo": None,
        "attachments": [],
        "raw": {"downloadUrl": "https://files.example/original.eml", "expiresAt": "2026-12-06T10:15:00.000Z"},
        "replies": [],
    }
    requests: typing.List[httpx.Request] = []
    responses = [
        httpx.Response(200, json=received),
        httpx.Response(202, json={"id": "018f7a35-1111-7111-8111-111111111111", "status": "Queued"}),
    ]

    def transport(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return responses.pop(0)

    client = SegmentflowClient(api_key="sf_test_key", httpx_client=httpx.Client(transport=httpx.MockTransport(transport)))
    email = client.emails.receiving.get(received_id)
    assert email.arrivals[0].tag == "order-1042"
    try:
        client.emails.send(template_key="support-reply", to={"email": email.from_}, in_reply_to=email.id)
    except Exception:  # the canned 202 is not a full EmailSend
        pass

    assert str(requests[1].url) == "https://api.segmentflow.ai/api/v1/emails"
    sent = json.loads(requests[1].content)
    assert sent["inReplyTo"] == received_id
    assert sent["to"] == {"email": event.data.from_}
