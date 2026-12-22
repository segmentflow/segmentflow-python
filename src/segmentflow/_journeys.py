from __future__ import annotations

import typing
import uuid

from ._generated.core.request_options import RequestOptions
from ._generated.journeys.client import OMIT
from ._generated.journeys.client import AsyncJourneysClient as _GeneratedAsyncJourneysClient
from ._generated.journeys.client import JourneysClient as _GeneratedJourneysClient
from ._generated.journeys.types.trigger_journeys_request_profile import TriggerJourneysRequestProfile
from ._generated.journeys.types.trigger_journeys_response import TriggerJourneysResponse


class JourneysClient(_GeneratedJourneysClient):
    """
    Journeys started from your server. ``trigger`` creates an idempotency key
    when you pass none, so the SDK's automatic retries never start the same
    Journey twice. Pass your own key (for example ``onboarding:user_42``) to
    stay safe across restarts too.
    """

    def trigger(
        self,
        journey_key: str,
        *,
        profile: TriggerJourneysRequestProfile,
        variables: typing.Optional[typing.Dict[str, typing.Any]] = OMIT,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> TriggerJourneysResponse:
        return super().trigger(
            journey_key,
            profile=profile,
            variables=variables,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
        )


class AsyncJourneysClient(_GeneratedAsyncJourneysClient):
    """Journeys for ``AsyncSegmentflowClient``; see ``JourneysClient``."""

    async def trigger(
        self,
        journey_key: str,
        *,
        profile: TriggerJourneysRequestProfile,
        variables: typing.Optional[typing.Dict[str, typing.Any]] = OMIT,
        idempotency_key: typing.Optional[str] = None,
        request_options: typing.Optional[RequestOptions] = None,
    ) -> TriggerJourneysResponse:
        return await super().trigger(
            journey_key,
            profile=profile,
            variables=variables,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            request_options=request_options,
        )
