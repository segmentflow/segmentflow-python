from __future__ import annotations

import typing
import uuid

from ._generated.conversations.client import OMIT
from ._generated.conversations.client import AsyncConversationsClient as _GeneratedAsyncConversationsClient
from ._generated.conversations.client import ConversationsClient as _GeneratedConversationsClient
from ._generated.core.request_options import RequestOptions
from ._generated.types.external_conversation_reply import ExternalConversationReply


class ConversationsClient(_GeneratedConversationsClient):
    """
    The email threads in your Mailboxes. ``reply`` creates an idempotency key
    when you pass none, so the SDK's automatic retries never answer a customer
    twice. Pass your own key (for example the received email's id) to stay safe
    across restarts and repeated webhooks too.
    """

    def reply(
        self,
        id: str,
        *,
        text: str,
        answers_email_id: typing.Optional[str] = OMIT,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> ExternalConversationReply:
        return super().reply(
            id,
            text=text,
            answers_email_id=answers_email_id,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
        )


class AsyncConversationsClient(_GeneratedAsyncConversationsClient):
    """Conversations for ``AsyncSegmentflowClient``; see ``ConversationsClient``."""

    async def reply(
        self,
        id: str,
        *,
        text: str,
        answers_email_id: typing.Optional[str] = OMIT,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> ExternalConversationReply:
        return await super().reply(
            id,
            text=text,
            answers_email_id=answers_email_id,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
        )
