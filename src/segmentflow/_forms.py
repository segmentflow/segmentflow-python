from __future__ import annotations

import typing
import uuid

from ._generated.core.request_options import RequestOptions
from ._generated.forms.client import OMIT
from ._generated.forms.client import AsyncFormsClient as _GeneratedAsyncFormsClient
from ._generated.forms.client import FormsClient as _GeneratedFormsClient
from ._generated.forms.types.submit_forms_response import SubmitFormsResponse


class FormsClient(_GeneratedFormsClient):
    """
    Form sign-ups sent from your server. ``submit`` creates an idempotency key
    when you pass none, so the SDK's automatic retries never sign a visitor up
    twice. Pass your own key (for example the ID of your own sign-up record) to
    stay safe across restarts too.
    """

    def submit(
        self,
        website_form_id: str,
        *,
        email: str,
        fields: typing.Optional[typing.Dict[str, typing.Any]] = OMIT,
        consent_given: typing.Optional[bool] = OMIT,
        page_url: typing.Optional[str] = OMIT,
        referrer_url: typing.Optional[str] = OMIT,
        locale: typing.Optional[str] = OMIT,
        timezone: typing.Optional[str] = OMIT,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> SubmitFormsResponse:
        return super().submit(
            website_form_id,
            email=email,
            fields=fields,
            consent_given=consent_given,
            page_url=page_url,
            referrer_url=referrer_url,
            locale=locale,
            timezone=timezone,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
        )


class AsyncFormsClient(_GeneratedAsyncFormsClient):
    """Form sign-ups for ``AsyncSegmentflowClient``; see ``FormsClient``."""

    async def submit(
        self,
        website_form_id: str,
        *,
        email: str,
        fields: typing.Optional[typing.Dict[str, typing.Any]] = OMIT,
        consent_given: typing.Optional[bool] = OMIT,
        page_url: typing.Optional[str] = OMIT,
        referrer_url: typing.Optional[str] = OMIT,
        locale: typing.Optional[str] = OMIT,
        timezone: typing.Optional[str] = OMIT,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> SubmitFormsResponse:
        return await super().submit(
            website_form_id,
            email=email,
            fields=fields,
            consent_given=consent_given,
            page_url=page_url,
            referrer_url=referrer_url,
            locale=locale,
            timezone=timezone,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
        )
