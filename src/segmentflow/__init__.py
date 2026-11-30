"""Send email from your server with Segmentflow."""

from __future__ import annotations

import typing

from . import _generated
from ._client import AsyncSegmentflowClient, SegmentflowClient, SegmentflowError
from ._emails import AsyncEmailsClient, EmailsClient
from ._generated import (
    BadRequestError,
    BatchSendEmailsRequestDefaults,
    BatchSendEmailsRequestItemsItem,
    BatchSendEmailsResponse,
    ConflictError,
    ForbiddenError,
    GetByKeyTemplatesResponse,
    GetEmailsResponse,
    GetTemplatesResponse,
    InternalServerError,
    ListTemplatesResponseItem,
    NotFoundError,
    SegmentflowClientEnvironment,
    SendEmailsRequestContent,
    SendEmailsRequestTo,
    SendEmailsResponse,
    TooManyRequestsError,
    UnauthorizedError,
)
from ._generated.core.api_error import ApiError
from ._version import __version__

__all__ = [
    "ApiError",
    "AsyncEmailsClient",
    "AsyncSegmentflowClient",
    "BadRequestError",
    "BatchSendEmailsRequestDefaults",
    "BatchSendEmailsRequestItemsItem",
    "BatchSendEmailsResponse",
    "ConflictError",
    "EmailsClient",
    "ForbiddenError",
    "GetByKeyTemplatesResponse",
    "GetEmailsResponse",
    "GetTemplatesResponse",
    "InternalServerError",
    "ListTemplatesResponseItem",
    "NotFoundError",
    "SegmentflowClient",
    "SegmentflowClientEnvironment",
    "SegmentflowError",
    "SendEmailsRequestContent",
    "SendEmailsRequestTo",
    "SendEmailsResponse",
    "TooManyRequestsError",
    "UnauthorizedError",
    "__version__",
]


def __getattr__(name: str) -> typing.Any:
    # Every other generated request and response type, by the same name.
    return getattr(_generated, name)
