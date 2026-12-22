from __future__ import annotations

import datetime as dt
import typing
import uuid

from ._generated.core.request_options import RequestOptions
from ._generated.events.client import OMIT
from ._generated.events.client import AsyncEventsClient as _GeneratedAsyncEventsClient
from ._generated.events.client import EventsClient as _GeneratedEventsClient
from ._generated.events.types.track_events_request_profile import TrackEventsRequestProfile
from ._generated.events.types.track_events_response import TrackEventsResponse


class EventsClient(_GeneratedEventsClient):
    """
    Business events, orders and refunds from your server. ``track`` creates an
    idempotency key when you pass none, so the SDK's automatic retries never
    record the same event twice. Pass your own key (for example
    ``trial.started:user_42``) to stay safe across restarts too. Orders need no
    key: their ``source`` and ``order_id`` (plus ``refund_id``) identify them.
    """

    def track(
        self,
        *,
        event: str,
        profile: TrackEventsRequestProfile,
        data: typing.Optional[typing.Dict[str, typing.Any]] = OMIT,
        reference_id: typing.Optional[str] = OMIT,
        redacted_data_paths: typing.Optional[typing.Sequence[str]] = OMIT,
        occurred_at: typing.Optional[dt.datetime] = OMIT,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> TrackEventsResponse:
        return super().track(
            event=event,
            profile=profile,
            data=data,
            reference_id=reference_id,
            redacted_data_paths=redacted_data_paths,
            occurred_at=occurred_at,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
        )


class AsyncEventsClient(_GeneratedAsyncEventsClient):
    """Events and orders for ``AsyncSegmentflowClient``; see ``EventsClient``."""

    async def track(
        self,
        *,
        event: str,
        profile: TrackEventsRequestProfile,
        data: typing.Optional[typing.Dict[str, typing.Any]] = OMIT,
        reference_id: typing.Optional[str] = OMIT,
        redacted_data_paths: typing.Optional[typing.Sequence[str]] = OMIT,
        occurred_at: typing.Optional[dt.datetime] = OMIT,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> TrackEventsResponse:
        return await super().track(
            event=event,
            profile=profile,
            data=data,
            reference_id=reference_id,
            redacted_data_paths=redacted_data_paths,
            occurred_at=occurred_at,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
        )
