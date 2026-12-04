"""
Webhook verification. Segmentflow signs every webhook request with the
Standard Webhooks scheme (https://www.standardwebhooks.com): the
``webhook-signature`` header holds ``v1,`` plus the base64 HMAC-SHA256 of
``{webhook-id}.{webhook-timestamp}.{body}``, keyed with the endpoint's signing
secret. During a secret rotation it holds one signature per secret, separated
by spaces.

Standard library only (``hmac``, ``hashlib``, ``base64``), and synchronous.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import time
import typing

import pydantic

from ._errors import SegmentflowError
from ._generated.core.pydantic_utilities import IS_PYDANTIC_V2, UniversalBaseModel, parse_obj_as
from ._generated.types.webhook_event import WebhookEvent

WEBHOOK_SECRET_ENV = "SEGMENTFLOW_WEBHOOK_SECRET"
#: Requests more than 5 minutes from this server's clock are refused.
WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS = 5 * 60

_SECRET_PREFIX = "whsec_"
_SIGNATURE_PREFIX = "v1,"
_HEADER_NAMES = ("webhook-id", "webhook-timestamp", "webhook-signature")
_DIGITS = re.compile(r"^[0-9]+$")

WebhookVerificationErrorReason = typing.Literal[
    "missing_header",
    "invalid_signature",
    "timestamp_too_old",
    "timestamp_in_future",
    "invalid_payload",
]

WebhookBody = typing.Union[str, bytes, bytearray, memoryview]
WebhookHeaders = typing.Mapping[str, str]


class WebhookVerificationError(Exception):
    """
    The request didn't come from Segmentflow, was changed on the way, is too
    old or too new to trust, or isn't a Webhook Event. Answer ``400`` and log
    ``reason``.
    """

    def __init__(self, reason: WebhookVerificationErrorReason, message: str) -> None:
        super().__init__(message)
        self.reason: WebhookVerificationErrorReason = reason


class UnknownWebhookEvent(UniversalBaseModel):
    """
    An event whose type is newer than this SDK version. It still verified:
    handle the types you know and ignore the rest, or upgrade the SDK.
    """

    type: str
    id: str
    version: float
    occurred_at: str = pydantic.Field(alias="occurredAt")
    organization_id: str = pydantic.Field(alias="organizationId")
    test: bool
    data: typing.Dict[str, typing.Any]

    if IS_PYDANTIC_V2:
        model_config: typing.ClassVar[pydantic.ConfigDict] = pydantic.ConfigDict(  # type: ignore[misc]
            extra="allow", frozen=True, populate_by_name=True
        )
    else:

        class Config:
            frozen = True
            extra = pydantic.Extra.allow
            allow_population_by_field_name = True


def _event_type_of(model: typing.Any) -> str:
    fields = getattr(model, "model_fields", None) or model.__fields__
    return typing.cast(str, fields["type"].default)


#: Every event type this SDK version has a model for.
KNOWN_WEBHOOK_EVENT_TYPES: typing.FrozenSet[str] = frozenset(
    _event_type_of(member) for member in typing.get_args(typing.get_args(WebhookEvent)[0])
)


def verify_webhook(
    payload: WebhookBody,
    headers: WebhookHeaders,
    *,
    secret: typing.Union[str, typing.Sequence[str], None] = None,
) -> typing.Union[WebhookEvent, UnknownWebhookEvent]:
    """
    Checks that a webhook request came from Segmentflow and returns its event.

        import segmentflow

        # Flask: verify the raw body before parsing it.
        @app.post("/webhooks/segmentflow")
        def segmentflow_webhook():
            try:
                event = segmentflow.webhooks.verify(request.get_data(), request.headers)
            except segmentflow.WebhookVerificationError as error:
                return {"error": error.reason}, 400
            if event.type == "form.submitted":
                ...
            return "", 204

    ``secret`` is the endpoint's signing secret (``whsec_...``), or a list of
    them during a rotation; it defaults to ``SEGMENTFLOW_WEBHOOK_SECRET``.

    Raises ``WebhookVerificationError`` when the signature doesn't match any
    secret, the timestamp is more than 5 minutes off, a header is missing or
    the body isn't a Webhook Event.
    """
    body = _to_bytes(payload)
    keys = [_decode_secret(value) for value in _resolve_secrets(secret)]

    webhook_id, timestamp, signature_header = (_read_header(headers, name) for name in _HEADER_NAMES)
    if not webhook_id or not timestamp or not signature_header:
        missing = ", ".join(name for name in _HEADER_NAMES if not _read_header(headers, name))
        raise WebhookVerificationError(
            "missing_header", f"The request has no {missing} header. Is it a Segmentflow webhook?"
        )

    if not _DIGITS.match(timestamp):
        raise WebhookVerificationError(
            "invalid_signature", "The webhook-timestamp header is not a Unix time in seconds."
        )
    sent_at = int(timestamp)
    now = int(_now())
    if now - sent_at > WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS:
        raise WebhookVerificationError(
            "timestamp_too_old",
            "The webhook was signed more than 5 minutes ago. Check this server's clock, or a replayed request.",
        )
    if sent_at - now > WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS:
        raise WebhookVerificationError(
            "timestamp_in_future",
            "The webhook is signed more than 5 minutes in the future. Check this server's clock.",
        )

    signed_content = f"{webhook_id}.{sent_at}.".encode() + body
    signatures = [
        decoded
        for part in signature_header.split(" ")
        if part.startswith(_SIGNATURE_PREFIX)
        for decoded in [_decode_base64(part[len(_SIGNATURE_PREFIX) :])]
        if decoded is not None
    ]
    verified = False
    for key in keys:
        expected = hmac.new(key, signed_content, hashlib.sha256).digest()
        for signature in signatures:
            if hmac.compare_digest(expected, signature):
                verified = True
    if not verified:
        raise WebhookVerificationError(
            "invalid_signature",
            "No signature matches the signing secret. Check the secret, and verify the raw body "
            "exactly as received, before any parsing.",
        )

    return _parse_event(body)


class Webhooks:
    """``webhooks.verify(payload, headers)``: see ``verify_webhook``."""

    @staticmethod
    def verify(
        payload: WebhookBody,
        headers: WebhookHeaders,
        *,
        secret: typing.Union[str, typing.Sequence[str], None] = None,
    ) -> typing.Union[WebhookEvent, UnknownWebhookEvent]:
        return verify_webhook(payload, headers, secret=secret)


#: ``segmentflow.webhooks.verify(payload, headers)``. It needs no API key.
webhooks = Webhooks()


def _now() -> float:
    return time.time()


def _resolve_secrets(secret: typing.Union[str, typing.Sequence[str], None]) -> typing.List[str]:
    secrets = [secret] if isinstance(secret, str) else list(secret or [])
    secrets = [value for value in secrets if value]
    if not secrets and os.environ.get(WEBHOOK_SECRET_ENV):
        secrets.append(os.environ[WEBHOOK_SECRET_ENV])
    if not secrets:
        raise SegmentflowError(
            f"Missing webhook signing secret. Pass secret=... or set {WEBHOOK_SECRET_ENV}."
        )
    return secrets


def _decode_secret(secret: str) -> bytes:
    encoded = secret[len(_SECRET_PREFIX) :] if secret.startswith(_SECRET_PREFIX) else secret
    key = _decode_base64(encoded)
    if not key:
        raise SegmentflowError(
            "The webhook signing secret is not valid. Copy it again from the endpoint's page: "
            "it starts with whsec_."
        )
    return key


def _decode_base64(value: str) -> typing.Optional[bytes]:
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        return None


def _read_header(headers: WebhookHeaders, name: str) -> typing.Optional[str]:
    # Flask, Django and Starlette headers match names case-insensitively;
    # a plain dict may not.
    value = headers.get(name)
    if value is None:
        value = next((item for key, item in headers.items() if key.lower() == name), None)
    return value or None


def _to_bytes(payload: WebhookBody) -> bytes:
    if isinstance(payload, str):
        return payload.encode()
    if isinstance(payload, (bytes, bytearray, memoryview)):
        return bytes(payload)
    raise TypeError(
        "verify needs the raw request body as str or bytes, not a parsed object: "
        "request.get_data() in Flask, request.body in Django, await request.body() in FastAPI."
    )


def _parse_event(body: bytes) -> typing.Union[WebhookEvent, UnknownWebhookEvent]:
    try:
        event = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as error:
        raise WebhookVerificationError("invalid_payload", "The signed body is not JSON.") from error
    if not isinstance(event, dict) or not isinstance(event.get("type"), str):
        raise WebhookVerificationError("invalid_payload", "The signed body is not a Segmentflow Webhook Event.")
    try:
        if event["type"] in KNOWN_WEBHOOK_EVENT_TYPES:
            return typing.cast(WebhookEvent, parse_obj_as(WebhookEvent, event))  # type: ignore[arg-type]
        return parse_obj_as(UnknownWebhookEvent, event)
    except pydantic.ValidationError as error:
        raise WebhookVerificationError(
            "invalid_payload", "The signed body is not a Segmentflow Webhook Event."
        ) from error
