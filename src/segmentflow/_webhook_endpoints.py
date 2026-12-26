"""Keep webhook mutations single-attempt, including raw and async calls."""

from __future__ import annotations

from functools import wraps
from typing import Callable, Optional, ParamSpec, TypeVar, cast

from ._generated.core.client_wrapper import AsyncClientWrapper, SyncClientWrapper
from ._generated.core.request_options import RequestOptions
from ._generated.webhook_endpoints.client import (
    AsyncWebhookEndpointsClient as _AsyncClient,
    WebhookEndpointsClient as _Client,
)
from ._generated.webhook_endpoints.raw_client import (
    AsyncRawWebhookEndpointsClient,
    RawWebhookEndpointsClient,
)

_P = ParamSpec("_P")
_R = TypeVar("_R")


def _once(method: Callable[_P, _R]) -> Callable[_P, _R]:
    """Fern's request_options is keyword-only. Preserve its other settings."""
    @wraps(method)
    def call(*args: _P.args, **kwargs: _P.kwargs) -> _R:
        options = cast(Optional[RequestOptions], kwargs.get("request_options"))
        kwargs["request_options"] = {**(options or {}), "max_retries": 0}
        return method(*args, **kwargs)

    return call


class _Raw(RawWebhookEndpointsClient):
    create = _once(RawWebhookEndpointsClient.create)
    update = _once(RawWebhookEndpointsClient.update)
    delete = _once(RawWebhookEndpointsClient.delete)
    rotate_secret = _once(RawWebhookEndpointsClient.rotate_secret)
    test = _once(RawWebhookEndpointsClient.test)
    resend_delivery = _once(RawWebhookEndpointsClient.resend_delivery)
    resend_failed = _once(RawWebhookEndpointsClient.resend_failed)


class _AsyncRaw(AsyncRawWebhookEndpointsClient):
    create = _once(AsyncRawWebhookEndpointsClient.create)
    update = _once(AsyncRawWebhookEndpointsClient.update)
    delete = _once(AsyncRawWebhookEndpointsClient.delete)
    rotate_secret = _once(AsyncRawWebhookEndpointsClient.rotate_secret)
    test = _once(AsyncRawWebhookEndpointsClient.test)
    resend_delivery = _once(AsyncRawWebhookEndpointsClient.resend_delivery)
    resend_failed = _once(AsyncRawWebhookEndpointsClient.resend_failed)


class WebhookEndpointsClient(_Client):
    def __init__(self, *, client_wrapper: SyncClientWrapper):
        self._raw_client = _Raw(client_wrapper=client_wrapper)


class AsyncWebhookEndpointsClient(_AsyncClient):
    def __init__(self, *, client_wrapper: AsyncClientWrapper):
        self._raw_client = _AsyncRaw(client_wrapper=client_wrapper)
