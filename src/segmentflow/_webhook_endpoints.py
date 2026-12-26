"""Keep webhook mutations single-attempt, including raw and async calls."""

from __future__ import annotations

from ._generated.core.client_wrapper import AsyncClientWrapper, SyncClientWrapper
from ._generated.webhook_endpoints.client import (
    AsyncWebhookEndpointsClient as _AsyncClient,
    WebhookEndpointsClient as _Client,
)
from ._generated.webhook_endpoints.raw_client import (
    AsyncRawWebhookEndpointsClient,
    RawWebhookEndpointsClient,
)
from ._once import once


class _Raw(RawWebhookEndpointsClient):
    create = once(RawWebhookEndpointsClient.create)
    update = once(RawWebhookEndpointsClient.update)
    delete = once(RawWebhookEndpointsClient.delete)
    rotate_secret = once(RawWebhookEndpointsClient.rotate_secret)
    test = once(RawWebhookEndpointsClient.test)
    resend_delivery = once(RawWebhookEndpointsClient.resend_delivery)
    resend_failed = once(RawWebhookEndpointsClient.resend_failed)


class _AsyncRaw(AsyncRawWebhookEndpointsClient):
    create = once(AsyncRawWebhookEndpointsClient.create)
    update = once(AsyncRawWebhookEndpointsClient.update)
    delete = once(AsyncRawWebhookEndpointsClient.delete)
    rotate_secret = once(AsyncRawWebhookEndpointsClient.rotate_secret)
    test = once(AsyncRawWebhookEndpointsClient.test)
    resend_delivery = once(AsyncRawWebhookEndpointsClient.resend_delivery)
    resend_failed = once(AsyncRawWebhookEndpointsClient.resend_failed)


class WebhookEndpointsClient(_Client):
    def __init__(self, *, client_wrapper: SyncClientWrapper):
        self._raw_client = _Raw(client_wrapper=client_wrapper)


class AsyncWebhookEndpointsClient(_AsyncClient):
    def __init__(self, *, client_wrapper: AsyncClientWrapper):
        self._raw_client = _AsyncRaw(client_wrapper=client_wrapper)
