"""Check a reusable Template using two disposable Profiles and local email capture.

Run with uv run python scripts/smoke_profile_template.py. The test changes
vehicleModel and recommendedService on both Profiles. Configure the local
API to capture mail and seed a Template with those properties and fallback
text. Both test recipients should be subscribed to the test group.
"""

from __future__ import annotations

import time

import httpx

from segmentflow import RemoveProfileProperty, SegmentflowClient, SetProfileProperty

from smoke_send import FINAL_STATUSES, require_env


def main() -> None:
    base_url = require_env("SEGMENTFLOW_BASE_URL")
    url = httpx.URL(base_url)
    if url.scheme not in ("http", "https") or url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Use the local QA API with local mail capture.")
    client = SegmentflowClient(base_url=base_url)
    profile_a = require_env("PROFILE_A_ID")
    profile_b = require_env("PROFILE_B_ID")
    if profile_a == profile_b:
        raise SystemExit("Choose two different test Profiles.")
    key = require_env("TEMPLATE_KEY")
    sender = require_env("SENDER_PROFILE_ID")
    group = require_env("SUBSCRIPTION_GROUP_ID")

    for profile_id, vehicle, service in [
        (profile_a, "RAV4", "Tires"),
        (profile_b, "Camry", "Brakes"),
        (profile_b, "Camry", None),
    ]:
        if service is None:
            client.profiles.edit_properties(
                profile_id, changes=[RemoveProfileProperty(property_name="recommendedService")]
            )
        else:
            client.profiles.edit_properties(profile_id, changes=[
                SetProfileProperty(property_name="vehicleModel", value=vehicle, create_property=True),
                SetProfileProperty(property_name="recommendedService", value=service, create_property=True),
            ])
        profile = client.profiles.get(profile_id)
        props = {entry.name: entry.value for entry in profile.properties.values()}
        if props.get("vehicleModel") != vehicle or props.get("recommendedService") != service:
            raise SystemExit("Profile property readback failed.")
        sent = client.emails.send(
            template_key=key, profile_id=profile_id, sender_profile_id=sender, subscription_group_id=group
        )
        deadline = time.monotonic() + 90
        email = client.emails.get(sent.id)
        while email.status not in FINAL_STATUSES and time.monotonic() < deadline:
            time.sleep(2)
            email = client.emails.get(sent.id)
        print(f"{sent.id}: {email.status}, expect {vehicle} and {service or 'fallback'}")
        if email.status != "Sent":
            raise SystemExit(email.skipped_reason or email.failure_reason or "Delivery did not finish.")


if __name__ == "__main__":
    main()
