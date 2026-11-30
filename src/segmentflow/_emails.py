from __future__ import annotations

import typing
import uuid

from ._generated.core.request_options import RequestOptions
from ._generated.emails.client import AsyncEmailsClient as _GeneratedAsyncEmailsClient
from ._generated.emails.client import EmailsClient as _GeneratedEmailsClient
from ._generated.emails.types.send_emails_request_content import SendEmailsRequestContent
from ._generated.emails.types.send_emails_response import SendEmailsResponse

Purpose = typing.Literal["transactional", "marketing", "newsletter"]


def _rendered_content(html: str, text: typing.Optional[str]) -> SendEmailsRequestContent:
    # The API labels HTML a caller rendered itself as "jsx-email" content,
    # whatever produced it (Jinja, Django templates, MJML, ...).
    if text is None:
        return SendEmailsRequestContent(type="rendered", renderer="jsx-email", html=html)
    return SendEmailsRequestContent(type="rendered", renderer="jsx-email", html=html, text=text)


class EmailsClient(_GeneratedEmailsClient):
    """
    Email sends. ``send`` creates an idempotency key when you pass none, so the
    SDK's automatic retries never send the same email twice. Pass your own key
    (for example ``"order-1042-receipt"``) to stay safe across restarts too.
    """

    def send(
        self,
        *,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
        **kwargs: typing.Any,
    ) -> SendEmailsResponse:
        return super().send(
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
            **kwargs,
        )

    def send_html(
        self,
        *,
        html: str,
        subject: str,
        purpose: Purpose,
        text: typing.Optional[str] = None,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
        **kwargs: typing.Any,
    ) -> SendEmailsResponse:
        """
        Sends HTML you rendered yourself. ``purpose`` is ``"transactional"`` for
        receipts and password resets; ``"marketing"`` and ``"newsletter"`` need a
        ``subscription_group_id``. Other keyword arguments (``to``, ``from_``,
        ``reply_to``, ...) are the same as ``send``'s.
        """
        return self.send(
            content=_rendered_content(html, text),
            subject=subject,
            purpose=purpose,
            idempotency_key=idempotency_key,
            request_options=request_options,
            **kwargs,
        )


class AsyncEmailsClient(_GeneratedAsyncEmailsClient):
    """Email sends for ``AsyncSegmentflowClient``; see ``EmailsClient``."""

    async def send(
        self,
        *,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
        **kwargs: typing.Any,
    ) -> SendEmailsResponse:
        return await super().send(
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
            **kwargs,
        )

    async def send_html(
        self,
        *,
        html: str,
        subject: str,
        purpose: Purpose,
        text: typing.Optional[str] = None,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
        **kwargs: typing.Any,
    ) -> SendEmailsResponse:
        """Sends HTML you rendered yourself; see ``EmailsClient.send_html``."""
        return await self.send(
            content=_rendered_content(html, text),
            subject=subject,
            purpose=purpose,
            idempotency_key=idempotency_key,
            request_options=request_options,
            **kwargs,
        )
