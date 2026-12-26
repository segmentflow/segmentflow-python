from __future__ import annotations

import os
import typing

from ._broadcasts import AsyncBroadcastsClient, BroadcastsClient
from ._conversations import AsyncConversationsClient, ConversationsClient
from ._emails import AsyncEmailsClient, EmailsClient
from ._errors import SegmentflowError
from ._events import AsyncEventsClient, EventsClient
from ._forms import AsyncFormsClient, FormsClient
from ._generated.client import AsyncSegmentflowClient as _GeneratedAsyncClient
from ._generated.client import SegmentflowClient as _GeneratedClient
from ._journeys import AsyncJourneysClient, JourneysClient
from ._privacy import AsyncPrivacyRequestsClient, AsyncProfilesClient, PrivacyRequestsClient, ProfilesClient
from ._templates import AsyncTemplatesClient, TemplatesClient
from ._version import __version__
from ._webhook_endpoints import AsyncWebhookEndpointsClient, WebhookEndpointsClient
from ._webhooks import Webhooks, webhooks

if typing.TYPE_CHECKING:
    from ._generated.brand_kits.client import AsyncBrandKitsClient, BrandKitsClient

API_KEY_ENV = "SEGMENTFLOW_API_KEY"

__all__ = ["AsyncSegmentflowClient", "SegmentflowClient", "SegmentflowError"]


def _resolve_api_key(api_key: typing.Optional[str]) -> str:
    resolved = api_key or os.environ.get(API_KEY_ENV)
    if not resolved:
        raise SegmentflowError(
            f"Missing Segmentflow API key. Pass api_key=... or set {API_KEY_ENV}."
        )
    return resolved


def _with_sdk_header(
    headers: typing.Optional[typing.Dict[str, str]],
) -> typing.Dict[str, str]:
    return {"X-Segmentflow-Sdk": f"python/{__version__}", **(headers or {})}


class SegmentflowClient(_GeneratedClient):
    """
    Segmentflow API client for your server.

        from segmentflow import SegmentflowClient

        segmentflow = SegmentflowClient()  # reads SEGMENTFLOW_API_KEY
        segmentflow.emails.send(
            template_id="...", from_="Acme <orders@acme.com>", to={"email": "ada@example.com"}
        )
        segmentflow.forms.submit("<website form id>", email="ada@example.com")
        segmentflow.profiles.upsert(email="ada@example.com", first_name="Ada")
        segmentflow.templates.upload(
            "order-shipped", name="Order shipped", purpose="Transactional",
            subject="Order {{data.orderNumber}}", html=html,
        )
    """

    def __init__(
        self,
        *,
        api_key: typing.Optional[str] = None,
        headers: typing.Optional[typing.Dict[str, str]] = None,
        **kwargs: typing.Any,
    ) -> None:
        super().__init__(
            api_key=_resolve_api_key(api_key),
            headers=_with_sdk_header(headers),
            **kwargs,
        )
        self._segmentflow_broadcasts: typing.Optional[BroadcastsClient] = None
        self._sf_privacy: typing.Optional[PrivacyRequestsClient] = None
        self._sf_profiles: typing.Optional[ProfilesClient] = None
        self._sf_endpoints: typing.Optional[WebhookEndpointsClient] = None
        self._segmentflow_conversations: typing.Optional[ConversationsClient] = None
        self._segmentflow_emails: typing.Optional[EmailsClient] = None
        self._segmentflow_events: typing.Optional[EventsClient] = None
        self._segmentflow_forms: typing.Optional[FormsClient] = None
        self._segmentflow_journeys: typing.Optional[JourneysClient] = None
        self._segmentflow_templates: typing.Optional[TemplatesClient] = None

    @property
    def brand_kits(self) -> BrandKitsClient:
        return super().brand_kits

    @property
    def profiles(self) -> ProfilesClient:
        if self._sf_profiles is None:
            self._sf_profiles = ProfilesClient(client_wrapper=self._client_wrapper)
        return self._sf_profiles

    @property
    def privacy_requests(self) -> PrivacyRequestsClient:
        if self._sf_privacy is None:
            self._sf_privacy = PrivacyRequestsClient(client_wrapper=self._client_wrapper)
        return self._sf_privacy

    @property
    def webhook_endpoints(self) -> WebhookEndpointsClient:
        if self._sf_endpoints is None:
            self._sf_endpoints = WebhookEndpointsClient(client_wrapper=self._client_wrapper)
        return self._sf_endpoints

    @property
    def broadcasts(self) -> BroadcastsClient:
        if self._segmentflow_broadcasts is None:
            self._segmentflow_broadcasts = BroadcastsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_broadcasts

    @property
    def conversations(self) -> ConversationsClient:
        if self._segmentflow_conversations is None:
            self._segmentflow_conversations = ConversationsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_conversations

    @property
    def emails(self) -> EmailsClient:
        if self._segmentflow_emails is None:
            self._segmentflow_emails = EmailsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_emails

    @property
    def events(self) -> EventsClient:
        if self._segmentflow_events is None:
            self._segmentflow_events = EventsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_events

    @property
    def forms(self) -> FormsClient:
        if self._segmentflow_forms is None:
            self._segmentflow_forms = FormsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_forms

    @property
    def journeys(self) -> JourneysClient:
        if self._segmentflow_journeys is None:
            self._segmentflow_journeys = JourneysClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_journeys

    @property
    def templates(self) -> TemplatesClient:
        if self._segmentflow_templates is None:
            self._segmentflow_templates = TemplatesClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_templates

    @property
    def webhooks(self) -> Webhooks:
        """``webhooks.verify(payload, headers)`` checks a webhook and returns its typed event."""
        return webhooks


class AsyncSegmentflowClient(_GeneratedAsyncClient):
    """Async version of ``SegmentflowClient`` for asyncio apps (FastAPI, ...)."""

    def __init__(
        self,
        *,
        api_key: typing.Optional[str] = None,
        headers: typing.Optional[typing.Dict[str, str]] = None,
        **kwargs: typing.Any,
    ) -> None:
        super().__init__(
            api_key=_resolve_api_key(api_key),
            headers=_with_sdk_header(headers),
            **kwargs,
        )
        self._segmentflow_broadcasts: typing.Optional[AsyncBroadcastsClient] = None
        self._sf_privacy: typing.Optional[AsyncPrivacyRequestsClient] = None
        self._sf_profiles: typing.Optional[AsyncProfilesClient] = None
        self._sf_endpoints: typing.Optional[AsyncWebhookEndpointsClient] = None
        self._segmentflow_conversations: typing.Optional[AsyncConversationsClient] = None
        self._segmentflow_emails: typing.Optional[AsyncEmailsClient] = None
        self._segmentflow_events: typing.Optional[AsyncEventsClient] = None
        self._segmentflow_forms: typing.Optional[AsyncFormsClient] = None
        self._segmentflow_journeys: typing.Optional[AsyncJourneysClient] = None
        self._segmentflow_templates: typing.Optional[AsyncTemplatesClient] = None

    @property
    def brand_kits(self) -> AsyncBrandKitsClient:
        return super().brand_kits

    @property
    def profiles(self) -> AsyncProfilesClient:
        if self._sf_profiles is None:
            self._sf_profiles = AsyncProfilesClient(client_wrapper=self._client_wrapper)
        return self._sf_profiles

    @property
    def privacy_requests(self) -> AsyncPrivacyRequestsClient:
        if self._sf_privacy is None:
            self._sf_privacy = AsyncPrivacyRequestsClient(client_wrapper=self._client_wrapper)
        return self._sf_privacy

    @property
    def webhook_endpoints(self) -> AsyncWebhookEndpointsClient:
        if self._sf_endpoints is None:
            self._sf_endpoints = AsyncWebhookEndpointsClient(client_wrapper=self._client_wrapper)
        return self._sf_endpoints

    @property
    def broadcasts(self) -> AsyncBroadcastsClient:
        if self._segmentflow_broadcasts is None:
            self._segmentflow_broadcasts = AsyncBroadcastsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_broadcasts

    @property
    def conversations(self) -> AsyncConversationsClient:
        if self._segmentflow_conversations is None:
            self._segmentflow_conversations = AsyncConversationsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_conversations

    @property
    def emails(self) -> AsyncEmailsClient:
        if self._segmentflow_emails is None:
            self._segmentflow_emails = AsyncEmailsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_emails

    @property
    def events(self) -> AsyncEventsClient:
        if self._segmentflow_events is None:
            self._segmentflow_events = AsyncEventsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_events

    @property
    def forms(self) -> AsyncFormsClient:
        if self._segmentflow_forms is None:
            self._segmentflow_forms = AsyncFormsClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_forms

    @property
    def journeys(self) -> AsyncJourneysClient:
        if self._segmentflow_journeys is None:
            self._segmentflow_journeys = AsyncJourneysClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_journeys

    @property
    def templates(self) -> AsyncTemplatesClient:
        if self._segmentflow_templates is None:
            self._segmentflow_templates = AsyncTemplatesClient(client_wrapper=self._client_wrapper)
        return self._segmentflow_templates

    @property
    def webhooks(self) -> Webhooks:
        """``webhooks.verify(payload, headers)`` checks a webhook and returns its typed event."""
        return webhooks
