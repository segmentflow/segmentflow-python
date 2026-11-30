"""
Sends one real email through the package the way a customer's server would,
then follows its status until Segmentflow finishes with it.

    SEGMENTFLOW_API_KEY=... SMOKE_TO=you@example.com \
    SMOKE_FROM="Acme <hello@mail.acme.com>" uv run python scripts/smoke_send.py

SMOKE_FROM must be a sender on a verified Sending Domain. Set
SEGMENTFLOW_BASE_URL to try staging or a local API instead of production.
"""

from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timezone

from segmentflow import ApiError, SegmentflowClient

FINAL_STATUSES = {"Sent", "Failed", "Skipped", "DeliveryUnknown"}


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"Set {name} first. See the docstring at the top of this script.")
    return value


def main() -> int:
    to = require_env("SMOKE_TO")
    from_ = require_env("SMOKE_FROM")
    base_url = os.environ.get("SEGMENTFLOW_BASE_URL") or None
    segmentflow = SegmentflowClient(base_url=base_url) if base_url else SegmentflowClient()
    sent_at = datetime.now(timezone.utc).isoformat()

    try:
        sent = segmentflow.emails.send_html(
            html=f"<p>This email was sent with the segmentflow Python SDK.</p><p>Sent at {sent_at}.</p>",
            subject=f"segmentflow Python smoke test {sent_at}",
            purpose="transactional",
            from_=from_,
            to={"email": to},
        )
    except ApiError as error:
        print(f"Refused: {error.status_code} {error.body}")
        return 1
    print(f"Accepted: {sent.id} ({sent.status})")

    deadline = time.monotonic() + 90
    email = segmentflow.emails.get(sent.id)
    while email.status not in FINAL_STATUSES and time.monotonic() < deadline:
        print(f"  status: {email.status}")
        time.sleep(2)
        email = segmentflow.emails.get(sent.id)

    print(f"Final status: {email.status}")
    if email.skipped_reason:
        print(f"  skipped_reason: {email.skipped_reason}")
    if email.failure_reason:
        print(f"  failure_reason: {email.failure_reason} {email.failure_message or ''}")
    return 0 if email.status == "Sent" else 1


if __name__ == "__main__":
    sys.exit(main())
