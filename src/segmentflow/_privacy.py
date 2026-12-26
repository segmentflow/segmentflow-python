"""Single-attempt privacy actions, including raw and asynchronous calls."""

from ._generated.core.client_wrapper import AsyncClientWrapper, SyncClientWrapper
from ._generated.privacy_requests.client import (
    AsyncPrivacyRequestsClient as _AsyncPrivacy,
    PrivacyRequestsClient as _Privacy,
)
from ._generated.privacy_requests.raw_client import (
    AsyncRawPrivacyRequestsClient,
    RawPrivacyRequestsClient,
)
from ._generated.profiles.client import AsyncProfilesClient as _AsyncProfiles, ProfilesClient as _Profiles
from ._generated.profiles.raw_client import AsyncRawProfilesClient, RawProfilesClient
from ._once import once


class _RawPrivacy(RawPrivacyRequestsClient):
    create_export = once(RawPrivacyRequestsClient.create_export)
    create_download_link = once(RawPrivacyRequestsClient.create_download_link)


class _AsyncRawPrivacy(AsyncRawPrivacyRequestsClient):
    create_export = once(AsyncRawPrivacyRequestsClient.create_export)
    create_download_link = once(AsyncRawPrivacyRequestsClient.create_download_link)


class _RawProfiles(RawProfilesClient):
    batch_delete = once(RawProfilesClient.batch_delete)


class _AsyncRawProfiles(AsyncRawProfilesClient):
    batch_delete = once(AsyncRawProfilesClient.batch_delete)


class PrivacyRequestsClient(_Privacy):
    def __init__(self, *, client_wrapper: SyncClientWrapper):
        self._raw_client = _RawPrivacy(client_wrapper=client_wrapper)


class AsyncPrivacyRequestsClient(_AsyncPrivacy):
    def __init__(self, *, client_wrapper: AsyncClientWrapper):
        self._raw_client = _AsyncRawPrivacy(client_wrapper=client_wrapper)


class ProfilesClient(_Profiles):
    def __init__(self, *, client_wrapper: SyncClientWrapper):
        self._raw_client = _RawProfiles(client_wrapper=client_wrapper)


class AsyncProfilesClient(_AsyncProfiles):
    def __init__(self, *, client_wrapper: AsyncClientWrapper):
        self._raw_client = _AsyncRawProfiles(client_wrapper=client_wrapper)
