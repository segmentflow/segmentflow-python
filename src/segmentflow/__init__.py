"""Send email, Form sign-ups and your app's users from your server with Segmentflow."""

from __future__ import annotations

import typing

from . import _generated
from ._client import AsyncSegmentflowClient, SegmentflowClient, SegmentflowError
from ._emails import AsyncEmailsClient, EmailsClient
from ._forms import AsyncFormsClient, FormsClient
from ._generated import (
    BadRequestError,
    BatchSendEmailsRequestDefaults,
    BatchSendEmailsRequestItemsItem,
    BatchSendEmailsResponse,
    BatchUpsertProfilesRequestProfilesItem,
    BatchUpsertProfilesResponse,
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
    ServiceUnavailableError,
    SubmitFormsResponse,
    TooManyRequestsError,
    UnauthorizedError,
    UpsertProfilesResponse,
)
from ._generated.core.api_error import ApiError
from ._version import __version__

__all__ = [
    "ApiError",
    "AsyncEmailsClient",
    "AsyncFormsClient",
    "AsyncSegmentflowClient",
    "BadRequestError",
    "BatchSendEmailsRequestDefaults",
    "BatchSendEmailsRequestItemsItem",
    "BatchSendEmailsResponse",
    "BatchUpsertProfilesRequestProfilesItem",
    "BatchUpsertProfilesResponse",
    "ConflictError",
    "EmailsClient",
    "FormsClient",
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
    "ServiceUnavailableError",
    "SubmitFormsResponse",
    "TooManyRequestsError",
    "UnauthorizedError",
    "UpsertProfilesResponse",
    "__version__",
]


def __getattr__(name: str) -> typing.Any:
    # Every other generated request and response type, by the same name.
    return getattr(_generated, name)
