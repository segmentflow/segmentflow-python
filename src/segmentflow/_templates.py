from __future__ import annotations

import typing

from ._generated.core.request_options import RequestOptions
from ._generated.templates.client import AsyncTemplatesClient as _GeneratedAsyncTemplatesClient
from ._generated.templates.client import TemplatesClient as _GeneratedTemplatesClient
from ._generated.templates.types.upload_templates_request_purpose import UploadTemplatesRequestPurpose
from ._generated.templates.types.upload_templates_request_source import UploadTemplatesRequestSource
from ._generated.templates.types.upload_templates_request_variables_value import (
    UploadTemplatesRequestVariablesValue,
)
from ._generated.templates.types.upload_templates_response import UploadTemplatesResponse
from ._version import __version__

SDK_NAME = "segmentflow-python"

# The generated client's marker for "leave this field out of the request".
OMIT = typing.cast(typing.Any, ...)

# Each value is an UploadTemplatesRequestVariablesValue or a plain dict.
Variables = typing.Mapping[str, typing.Union[UploadTemplatesRequestVariablesValue, typing.Mapping[str, typing.Any]]]


def _source(
    source: typing.Optional[UploadTemplatesRequestSource],
    file_name: typing.Optional[str],
) -> UploadTemplatesRequestSource:
    if source is not None:
        return source
    if file_name is None:
        return UploadTemplatesRequestSource(renderer="html", sdk_name=SDK_NAME, sdk_version=__version__)
    return UploadTemplatesRequestSource(
        renderer="html", sdk_name=SDK_NAME, sdk_version=__version__, file_name=file_name
    )


class TemplatesClient(_GeneratedTemplatesClient):
    """
    Templates. ``upload`` saves HTML you rendered yourself (Jinja, Django
    templates, MJML, ...) as an Uploaded Template that you send by its key:
    ``emails.send(template_key=..., data={...})``.
    """

    def upload(
        self,
        template_key: str,
        *,
        name: str,
        purpose: UploadTemplatesRequestPurpose,
        subject: str,
        html: str,
        language: typing.Optional[str] = OMIT,
        text: typing.Optional[str] = OMIT,
        variables: typing.Optional[Variables] = OMIT,
        source: typing.Optional[UploadTemplatesRequestSource] = None,
        file_name: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> UploadTemplatesResponse:
        """
        Uploads HTML with ``{{data.<path>}}`` placeholders as an Uploaded
        Template under ``template_key``. ``variables`` gives each placeholder
        path an optional ``fallback``, ``sample`` and ``sensitive`` mark.
        Uploading the same key again adds a version, or changes nothing when
        the content is the same. ``file_name`` names the template's source file
        for Members; the SDK records itself as the source unless you pass
        ``source``.
        """
        return super().upload(
            template_key,
            name=name,
            purpose=purpose,
            subject=subject,
            html=html,
            language=language,
            text=text,
            variables=typing.cast(typing.Any, variables),
            source=_source(source, file_name),
            request_options=request_options,
        )


class AsyncTemplatesClient(_GeneratedAsyncTemplatesClient):
    """Templates for ``AsyncSegmentflowClient``; see ``TemplatesClient``."""

    async def upload(
        self,
        template_key: str,
        *,
        name: str,
        purpose: UploadTemplatesRequestPurpose,
        subject: str,
        html: str,
        language: typing.Optional[str] = OMIT,
        text: typing.Optional[str] = OMIT,
        variables: typing.Optional[Variables] = OMIT,
        source: typing.Optional[UploadTemplatesRequestSource] = None,
        file_name: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> UploadTemplatesResponse:
        """Uploads HTML as an Uploaded Template; see ``TemplatesClient.upload``."""
        return await super().upload(
            template_key,
            name=name,
            purpose=purpose,
            subject=subject,
            html=html,
            language=language,
            text=text,
            variables=typing.cast(typing.Any, variables),
            source=_source(source, file_name),
            request_options=request_options,
        )
