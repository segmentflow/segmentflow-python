from __future__ import annotations

import typing
import uuid

from typing_extensions import NotRequired, Unpack

from ._generated.core.request_options import RequestOptions
from ._generated.emails.client import AsyncEmailsClient as _GeneratedAsyncEmailsClient
from ._generated.emails.client import EmailsClient as _GeneratedEmailsClient
from ._generated.emails.types.generate_emails_response import (
    GenerateEmailsResponse,
    GenerateEmailsResponse_Created,
    GenerateEmailsResponse_Matched,
    GenerateEmailsResponse_NoMatch,
)
from ._generated.emails.types.send_emails_request_content import SendEmailsRequestContent
from ._generated.emails.types.send_emails_response import SendEmailsResponse

Purpose = typing.Literal["transactional", "marketing", "newsletter"]


class _PreviewFields(typing.TypedDict):
    brand_kit_id: str
    profile_id: str
    context: str
    personalize: NotRequired[typing.Optional[bool]]
    action_url: NotRequired[typing.Optional[str]]
    idempotency_key: NotRequired[typing.Optional[str]]
    request_options: NotRequired[typing.Optional[RequestOptions]]


_Selection = typing.Union[GenerateEmailsResponse_Matched, GenerateEmailsResponse_NoMatch]


def _creation_defaults(fields: _PreviewFields, client_timeout: typing.Optional[float]) -> None:
    if fields.get("idempotency_key") is None:
        fields["idempotency_key"] = str(uuid.uuid4())
    options = fields.get("request_options") or {}
    # The writer can run for two minutes. Keep caller-supplied timeouts.
    if "timeout" not in options and "timeout_in_seconds" not in options and client_timeout in (None, 60):
        fields["request_options"] = {**options, "timeout": 150}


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

    @typing.overload
    def generate(
        self, *, mode: typing.Literal["create"], **kwargs: Unpack[_PreviewFields]
    ) -> GenerateEmailsResponse_Created: ...

    @typing.overload
    def generate(
        self, *, mode: typing.Literal["select"] = "select", **kwargs: Unpack[_PreviewFields]
    ) -> _Selection: ...

    @typing.overload
    def generate(
        self, *, mode: typing.Optional[str] = None, **kwargs: Unpack[_PreviewFields]
    ) -> GenerateEmailsResponse: ...

    def generate(
        self, *, mode: typing.Optional[str] = None, **kwargs: Unpack[_PreviewFields]
    ) -> GenerateEmailsResponse:
        """Select a saved Template by default, or explicitly create a one-credit preview."""
        if mode is None:
            return super().generate(**kwargs)
        if mode == "create":
            _creation_defaults(kwargs, self._client_wrapper.get_timeout())
        return super().generate(mode=mode, **kwargs)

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

    @typing.overload
    async def generate(
        self, *, mode: typing.Literal["create"], **kwargs: Unpack[_PreviewFields]
    ) -> GenerateEmailsResponse_Created: ...

    @typing.overload
    async def generate(
        self, *, mode: typing.Literal["select"] = "select", **kwargs: Unpack[_PreviewFields]
    ) -> _Selection: ...

    @typing.overload
    async def generate(
        self, *, mode: typing.Optional[str] = None, **kwargs: Unpack[_PreviewFields]
    ) -> GenerateEmailsResponse: ...

    async def generate(
        self, *, mode: typing.Optional[str] = None, **kwargs: Unpack[_PreviewFields]
    ) -> GenerateEmailsResponse:
        """Select a saved Template by default, or explicitly create a one-credit preview."""
        if mode is None:
            return await super().generate(**kwargs)
        if mode == "create":
            _creation_defaults(kwargs, self._client_wrapper.get_timeout())
        return await super().generate(mode=mode, **kwargs)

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
