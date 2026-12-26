"""Never replay a Broadcast creation after an ambiguous response, even with raw responses."""

from __future__ import annotations

import typing

from ._generated.broadcasts.client import AsyncBroadcastsClient as _AsyncClient
from ._generated.broadcasts.client import BroadcastsClient as _Client
from ._generated.broadcasts.raw_client import OMIT, AsyncRawBroadcastsClient, RawBroadcastsClient
from ._generated.broadcasts.types import CreateBroadcastsRequestReplyTo, CreateBroadcastsResponse
from ._generated.core.client_wrapper import AsyncClientWrapper, SyncClientWrapper
from ._generated.core.http_response import AsyncHttpResponse, HttpResponse
from ._generated.core.request_options import RequestOptions


class _RawBroadcasts(RawBroadcastsClient):
    def create(
        self,
        *,
        segment_id: typing.Optional[str] = OMIT,
        segment_key: typing.Optional[str] = OMIT,
        from_: typing.Optional[str] = OMIT,
        subject: typing.Optional[str] = OMIT,
        reply_to: typing.Optional[CreateBroadcastsRequestReplyTo] = OMIT,
        html: typing.Optional[str] = OMIT,
        text: typing.Optional[str] = OMIT,
        name: typing.Optional[str] = OMIT,
        topic_id: typing.Optional[str] = OMIT,
        subscription_group_id: typing.Optional[str] = OMIT,
        template_id: typing.Optional[str] = OMIT,
        template_key: typing.Optional[str] = OMIT,
        send: typing.Optional[bool] = OMIT,
        scheduled_at: typing.Optional[str] = OMIT,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> HttpResponse[CreateBroadcastsResponse]:
        options: RequestOptions = {**(request_options or {}), "max_retries": 0}
        return super().create(
            segment_id=segment_id,
            segment_key=segment_key,
            from_=from_,
            subject=subject,
            reply_to=reply_to,
            html=html,
            text=text,
            name=name,
            topic_id=topic_id,
            subscription_group_id=subscription_group_id,
            template_id=template_id,
            template_key=template_key,
            send=send,
            scheduled_at=scheduled_at,
            request_options=options,
        )


class BroadcastsClient(_Client):
    def __init__(self, *, client_wrapper: SyncClientWrapper):
        self._raw_client = _RawBroadcasts(client_wrapper=client_wrapper)


class _AsyncRawBroadcasts(AsyncRawBroadcastsClient):
    async def create(
        self,
        *,
        segment_id: typing.Optional[str] = OMIT,
        segment_key: typing.Optional[str] = OMIT,
        from_: typing.Optional[str] = OMIT,
        subject: typing.Optional[str] = OMIT,
        reply_to: typing.Optional[CreateBroadcastsRequestReplyTo] = OMIT,
        html: typing.Optional[str] = OMIT,
        text: typing.Optional[str] = OMIT,
        name: typing.Optional[str] = OMIT,
        topic_id: typing.Optional[str] = OMIT,
        subscription_group_id: typing.Optional[str] = OMIT,
        template_id: typing.Optional[str] = OMIT,
        template_key: typing.Optional[str] = OMIT,
        send: typing.Optional[bool] = OMIT,
        scheduled_at: typing.Optional[str] = OMIT,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> AsyncHttpResponse[CreateBroadcastsResponse]:
        options: RequestOptions = {**(request_options or {}), "max_retries": 0}
        return await super().create(
            segment_id=segment_id,
            segment_key=segment_key,
            from_=from_,
            subject=subject,
            reply_to=reply_to,
            html=html,
            text=text,
            name=name,
            topic_id=topic_id,
            subscription_group_id=subscription_group_id,
            template_id=template_id,
            template_key=template_key,
            send=send,
            scheduled_at=scheduled_at,
            request_options=options,
        )


class AsyncBroadcastsClient(_AsyncClient):
    def __init__(self, *, client_wrapper: AsyncClientWrapper):
        self._raw_client = _AsyncRawBroadcasts(client_wrapper=client_wrapper)
