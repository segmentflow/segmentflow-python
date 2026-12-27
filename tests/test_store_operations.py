"""Catalog products, events, orders, Journeys and Conversations: the request each operation sends."""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import re
import typing

import httpx
import pytest

from segmentflow import (
    AsyncSegmentflowClient,
    ConflictError,
    DuplicateTemplatesRequestBody,
    ForbiddenError,
    InternalServerError,
    NotFoundError,
    SegmentflowClient,
    __version__,
)

API = "https://api.segmentflow.ai/api/v1"
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
PRODUCT_ID = "018f7a35-6666-7666-8666-666666666666"
PROFILE_ID = "018f7a35-5555-7555-8555-555555555555"
ENROLLMENT_ID = "018f7a35-7777-7777-8777-777777777777"
CONVERSATION_ID = "018f7a35-8888-7888-8888-888888888888"
RECEIVED_EMAIL_ID = "018f7a35-9999-7999-8999-999999999999"
MAILBOX_ID = "018f7a35-4444-7444-8444-444444444444"
NOW = "2026-11-20T10:00:00.000Z"
Json = typing.Dict[str, typing.Any]

PRODUCT: Json = {
    "id": PRODUCT_ID,
    "externalId": "8812345",
    "source": "api",
    "status": "active",
    "title": "Canvas Tote",
    "handle": None,
    "description": None,
    "price": "24.90",
    "compareAtPrice": None,
    "currency": "EUR",
    "primaryImageId": None,
    "primaryImageUrl": None,
    "primaryImageExternalId": None,
    "primaryImageAltText": None,
    "primaryImageIssue": None,
    "imageIds": [],
    "galleryImages": [],
    "productUrl": "https://shop.example.com/products/canvas-tote",
    "category": None,
    "tags": ["canvas"],
    "sku": None,
    "vendor": None,
    "featured": False,
    "lastSyncedAt": None,
    "createdAt": NOW,
    "updatedAt": NOW,
}
TRACKED: Json = {
    "eventId": ENROLLMENT_ID,
    "profileId": PROFILE_ID,
    "matchedJourneys": 1,
    "enrolledJourneys": 1,
    "skippedJourneys": 0,
}
TRIGGERED: Json = {"enrollmentId": ENROLLMENT_ID, "status": "queued"}
JOB: Json = {"success": True, "workflowId": "enrich-1", "status": "accepted", "message": "Started"}

ORDER: Json = {
    "type": "order",
    "source": "my-shop",
    "order_id": "1001",
    "occurred_at": dt.datetime(2026, 11, 20, 10, tzinfo=dt.timezone.utc),
    "currency": "EUR",
    "totals": {"total": 59.9, "shipping": 4.9},
    "customer": {"external_customer_id": "cus_123", "marketing_consent": "subscribed"},
    "line_items": [{"product_id": "8812345", "title": "Red mug", "quantity": 2, "unit_price": 27.5}],
}
ORDER_BODY: Json = {
    "type": "order",
    "source": "my-shop",
    "orderId": "1001",
    "occurredAt": "2026-11-20T10:00:00Z",
    "currency": "EUR",
    "totals": {"total": 59.9, "shipping": 4.9},
    "customer": {"externalCustomerId": "cus_123", "marketingConsent": "subscribed"},
    "lineItems": [{"productId": "8812345", "title": "Red mug", "quantity": 2, "unitPrice": 27.5}],
}
REFUND: Json = {
    "type": "refund",
    "source": "my-shop",
    "order_id": "1001",
    "refund_id": "re_1",
    "occurred_at": "2026-11-22T09:00:00+02:00",
    "currency": "EUR",
    "amount": 27.5,
}
REFUND_BODY: Json = {
    "type": "refund",
    "source": "my-shop",
    "orderId": "1001",
    "refundId": "re_1",
    "occurredAt": "2026-11-22T09:00:00+02:00",
    "currency": "EUR",
    "amount": 27.5,
}
BATCH_RESULT: Json = {
    "results": [
        {"index": 0, "status": "accepted", "outcome": "created", **TRACKED},
        {"index": 1, "status": "rejected", "code": "order_not_found", "message": "Not stored."},
    ],
    "summary": {"accepted": 1, "rejected": 1},
}
CONVERSATION: Json = {
    "id": CONVERSATION_ID,
    "mailbox": {"id": MAILBOX_ID, "name": "support", "displayName": "Support"},
    "subject": "Where is order 1042?",
    "status": "needs_reply",
    "spam": False,
    "unread": True,
    "emailCount": 1,
    "lastEmailAt": NOW,
    "createdAt": NOW,
    "latest": {
        "id": RECEIVED_EMAIL_ID,
        "from": "alex@example.com",
        "fromName": None,
        "snippet": "Where is it?",
        "attachmentCount": 0,
        "autoReply": False,
        "profileId": PROFILE_ID,
        "receivedAt": NOW,
    },
}
REPLY: Json = {
    "id": ENROLLMENT_ID,
    "conversationId": CONVERSATION_ID,
    "from": "support@example.com",
    "fromName": "Support",
    "replyTo": None,
    "to": "alex@example.com",
    "subject": "Re: Where is order 1042?",
    "text": "It ships today.",
    "sentBy": None,
    "source": "api",
    "apiKeyName": "Order bot",
    "createdAt": NOW,
    "sentAt": None,
    "delivery": "sending",
    "draftedWithAi": False,
}
TOTE: Json = {
    "title": "Canvas Tote",
    "price": "24.90",
    "currency": "EUR",
    "product_url": "https://shop.example.com/products/canvas-tote",
}
TOTE_BODY: Json = {
    "title": "Canvas Tote",
    "price": "24.90",
    "currency": "EUR",
    "productUrl": "https://shop.example.com/products/canvas-tote",
}


class Case(typing.NamedTuple):
    # The operation's name, its arguments, the request it sends and the API's answer.
    name: str
    args: typing.Sequence[typing.Any]
    kwargs: Json
    method: str
    path: str
    body: typing.Optional[Json]
    answer: Json
    idempotent: bool = False


GROUP_ID = "018f7a35-3333-7333-8333-333333333333"
BROADCAST_ID = "018f7a35-2222-7222-8222-222222222222"
GROUP = {
    "id": GROUP_ID, "name": "VIP", "description": None, "isDefault": False,
    "type": "OptIn", "channel": "Email", "isActive": True, "createdAt": NOW, "updatedAt": NOW,
}
SCHEDULED: Json = {
    "segment_key": "vip", "template_key": "launch", "topic_id": GROUP_ID,
    "from_": "hello@example.com", "scheduled_at": "in 1 hour", "send": True,
}

CONTENT_ID = "018f7a35-1111-7111-8111-111111111111"
CONTENT_CASES = [
    Case("templates.duplicate", [CONTENT_ID], {"request": DuplicateTemplatesRequestBody(name="Copy")}, "POST", f"/templates/{CONTENT_ID}/duplicate", {"name": "Copy"}, {}),
    Case("templates.archive", [CONTENT_ID], {}, "POST", f"/templates/{CONTENT_ID}/archive", None, {}),
    Case("templates.unarchive", [CONTENT_ID], {}, "POST", f"/templates/{CONTENT_ID}/unarchive", None, {}),
    Case("templates.assign_template_group", [CONTENT_ID], {"assignment": None}, "PUT", f"/templates/{CONTENT_ID}/template-group", {"assignment": None}, {}),
    Case("brand_kits.clear", [CONTENT_ID], {}, "POST", f"/brand-kit/{CONTENT_ID}/clear", None, {}),
    Case("brand_kits.set_default", [CONTENT_ID], {}, "POST", f"/brand-kit/{CONTENT_ID}/set-default", None, {}),
    Case("brand_kits.extract_from_website", [], {"website_url": "https://example.com"}, "POST", "/brand-kit/extract", {"websiteUrl": "https://example.com"}, {}),
    Case("assets.list", [], {}, "GET", "/assets", None, {}),
    Case("assets.create", [], {"filename": "hero.png", "content_type": "image/png", "size": 512, "s3key": "upload/hero.png"}, "POST", "/assets", {"filename": "hero.png", "contentType": "image/png", "size": 512, "s3Key": "upload/hero.png"}, {}),
    Case("assets.get_upload_url", [], {"filename": "hero.png", "content_type": "image/png", "size": 512}, "POST", "/assets/upload-url", {"filename": "hero.png", "contentType": "image/png", "size": 512}, {}),
    Case("assets.request_upload", [], {"filename": "hero.png", "content_type": "image/png", "size": 512}, "POST", "/assets/upload-request", {"filename": "hero.png", "contentType": "image/png", "size": 512}, {}),
    Case("assets.finalize", [CONTENT_ID], {"alt_text": "Tea"}, "POST", f"/assets/{CONTENT_ID}/finalize", {"altText": "Tea"}, {}),
    Case("assets.update_metadata", [CONTENT_ID], {"tags": ["tea"]}, "PATCH", f"/assets/{CONTENT_ID}", {"tags": ["tea"]}, {}),
    Case("assets.enrich", [CONTENT_ID], {}, "POST", f"/assets/{CONTENT_ID}/enrich", None, {}),
    Case("assets.bulk_enrich", [], {"ids": [CONTENT_ID]}, "POST", "/assets/enrich", {"ids": [CONTENT_ID]}, {}),
    Case("assets.delete", [CONTENT_ID], {}, "DELETE", f"/assets/{CONTENT_ID}", None, {}),
    Case("background_jobs.status", ["job-1"], {}, "GET", "/background-jobs/job-1/status", None, {}),
]


ENDPOINT_ID = "018f7a35-1111-7111-8111-222222222222"
DELIVERY_ID = "018f7a35-1111-7111-8111-333333333333"
HOOK = f"/webhook-endpoints/{ENDPOINT_ID}"
LOG = f"{HOOK}/deliveries"
URL = "https://example.com/events"
ENDPOINT = {
    "id": ENDPOINT_ID, "url": URL, "description": None, "eventTypes": ["email.sent"],
    "version": 1, "status": "enabled", "revision": 1, "createdAt": NOW, "updatedAt": NOW,
    "failingSince": None, "disabledAt": None,
}
DELIVERY = {
    "id": DELIVERY_ID, "eventId": ENROLLMENT_ID, "eventType": "email.sent",
    "test": False, "status": "failed", "attemptCount": 1, "occurredAt": NOW,
    "lastAttemptAt": NOW, "nextAttemptAt": None, "lastResponseStatus": 400,
    "lastErrorKind": "http_status", "completedAt": NOW, "createdAt": NOW,
}

REQUEST_ID = "018f7a35-1111-7111-8111-444444444444"
PRIVACY = "/privacy-requests"
IDS = [PROFILE_ID, "018f7a35-5555-7555-8555-555555555556"]
ACCESS = {
    "id": REQUEST_ID, "type": "access", "status": "running", "source": "api",
    "subject": {"profileId": PROFILE_ID, "email": "alex@example.com"},
    "subjectReference": "masked", "requestedAt": NOW, "completedAt": None,
    "expiresAt": None, "failureReason": None, "resultReason": None,
}

CASES = [
    Case("profiles.batch_delete", [], {"ids": IDS, "mode": "remove"}, "DELETE", "/profiles",
         {"ids": IDS, "mode": "remove"}, {"deletedCount": 2}),
    Case("profiles.batch_delete", [], {"ids": IDS}, "DELETE", "/profiles",
         {"ids": IDS}, {"deletedCount": 2}),
    Case("privacy_requests.create_export", [], {"profile_id": PROFILE_ID}, "POST", f"{PRIVACY}/exports",
         {"profileId": PROFILE_ID}, {"created": False, "request": ACCESS}),
    Case("privacy_requests.create_export", [], {"email": "alex@example.com"}, "POST", f"{PRIVACY}/exports",
         {"email": "alex@example.com"}, {"created": True, "request": ACCESS}),
    Case("privacy_requests.list", [], {"cursor": REQUEST_ID, "limit": 5}, "GET",
         f"{PRIVACY}?cursor={REQUEST_ID}&limit=5", None, {"requests": [ACCESS], "nextCursor": None}),
    Case("privacy_requests.get", [REQUEST_ID], {}, "GET", f"{PRIVACY}/{REQUEST_ID}", None,
         {**ACCESS, "type": "erasure", "subject": None, "status": "completed"}),
    Case("privacy_requests.create_download_link", [REQUEST_ID], {}, "POST",
         f"{PRIVACY}/{REQUEST_ID}/download-link", None,
         {"url": "https://example.com/export", "fileName": "data.zip", "expiresIn": 300}),
    Case("webhook_endpoints.list", [], {}, "GET", "/webhook-endpoints", None,
         {"data": [{**ENDPOINT, "last24Hours": {"succeeded": 0, "failed": 1}}]}),
    Case("webhook_endpoints.create", [], {"url": URL, "event_types": ["email.sent"]},
         "POST", "/webhook-endpoints", {"url": URL, "eventTypes": ["email.sent"]}, {**ENDPOINT, "secret": "test-only"}),
    Case("webhook_endpoints.get", [ENDPOINT_ID], {}, "GET", HOOK, None, ENDPOINT),
    Case("webhook_endpoints.update", [ENDPOINT_ID], {"description": None, "expected_revision": 1},
         "PATCH", HOOK, {"description": None, "expectedRevision": 1}, ENDPOINT),
    Case("webhook_endpoints.rotate_secret", [ENDPOINT_ID], {}, "POST", f"{HOOK}/rotate-secret", None,
         {**ENDPOINT, "secret": "test-only", "previousSecretExpiresAt": NOW}),
    Case("webhook_endpoints.test", [ENDPOINT_ID], {"event_type": "email.sent"}, "POST", f"{HOOK}/test",
         {"eventType": "email.sent"}, {"eventId": ENROLLMENT_ID, "deliveryId": DELIVERY_ID, "eventType": "email.sent",
         "status": "failed", "attemptedAt": NOW, "durationMs": 5, "responseStatus": 400,
         "responseExcerpt": None, "errorKind": "http_status"}),
    Case("webhook_endpoints.list_deliveries", [ENDPOINT_ID],
         {"status": "failed", "event_type": "email.sent", "cursor": DELIVERY_ID, "limit": 5},
         "GET", f"{LOG}?status=failed&eventType=email.sent&cursor={DELIVERY_ID}&limit=5", None,
         {"data": [DELIVERY], "nextCursor": None}),
    Case("webhook_endpoints.get_delivery", [ENDPOINT_ID, DELIVERY_ID], {}, "GET", f"{LOG}/{DELIVERY_ID}", None,
         {**DELIVERY, "requestBody": "{}", "attempts": []}),
    Case("webhook_endpoints.resend_delivery", [ENDPOINT_ID, DELIVERY_ID], {}, "POST", f"{LOG}/{DELIVERY_ID}/resend", None, DELIVERY),
    Case("webhook_endpoints.resend_failed", [ENDPOINT_ID], {"since": dt.datetime(2026, 11, 20, 10, tzinfo=dt.timezone.utc)},
         "POST", f"{LOG}/resend-failed", {"since": "2026-11-20T10:00:00Z"}, {"queued": 1}),
    Case("assets.request_upload", [], {"filename": "hero.png", "content_type": "image/png", "size": 512},
         "POST", "/assets/upload-request", {"filename": "hero.png", "contentType": "image/png", "size": 512},
         {"assetId": CONTENT_ID, "uploadUrl": "https://upload.example.com/hero.png",
          "headers": {"content-type": "image/png"}, "expiresAt": NOW}),
    Case("assets.finalize", [CONTENT_ID], {"alt_text": "Tea"}, "POST", f"/assets/{CONTENT_ID}/finalize",
         {"altText": "Tea"}, {"asset": {"id": CONTENT_ID, "filename": "hero.png", "contentType": "image/png",
                                         "size": 512, "url": "https://cdn.example.com/hero.png",
                                         "width": 64, "height": 64, "createdAt": NOW}}),
    Case("brand_kits.extract_from_website", [], {"website_url": "https://example.com"}, "POST",
         "/brand-kit/extract", {"websiteUrl": "https://example.com"},
         {"success": True, "workflowId": "job-1", "message": "Started", "brandId": CONTENT_ID}),
    Case("templates.archive", [CONTENT_ID], {}, "POST", f"/templates/{CONTENT_ID}/archive", None,
         {"id": CONTENT_ID, "organizationId": GROUP_ID, "name": "Launch", "type": "Email", "status": "Archived",
          "statusBeforeArchive": "Active", "createdAt": NOW, "updatedAt": NOW}),
    Case("background_jobs.status", ["job-1"], {}, "GET", "/background-jobs/job-1/status", None,
         {"workflowId": "job-1", "workflowType": "asset", "status": "RUNNING", "startTime": NOW}),
    Case("assets.list", [], {}, "GET", "/assets", None, {"success": True, "assets": []}),
    Case("segments.get", ["vip"], {}, "GET", "/segments/vip", None, {
        "id": GROUP_ID, "key": "vip", "name": "VIP", "membershipType": "computed",
        "status": "Running", "userCount": 5, "createdAt": NOW, "updatedAt": NOW,
    }),
    Case("segments.preview", ["vip"], {}, "GET", "/segments/vip/preview", None,
         {"matchedUserCount": 5, "previewedAt": NOW}),
    Case("subscription_groups.list", [], {}, "GET", "/subscription-groups", None, {"data": [GROUP]}),
    Case("subscription_groups.get", [GROUP_ID], {}, "GET", f"/subscription-groups/{GROUP_ID}", None, GROUP),
    Case("subscription_groups.create", [], {"name": "VIP"}, "POST", "/subscription-groups", {"name": "VIP"}, GROUP),
    Case("subscription_groups.update", [GROUP_ID], {"is_active": False}, "PUT", f"/subscription-groups/{GROUP_ID}",
         {"isActive": False}, {**GROUP, "isActive": False}),
    Case("profiles.get_subscriptions", [PROFILE_ID], {}, "GET", f"/profiles/{PROFILE_ID}/subscriptions", None,
         {"profileId": PROFILE_ID, "subscriptionGroups": [{"id": GROUP_ID, "name": "VIP", "isSubscribed": True}]}),
    Case("broadcasts.create", [], {"segment_key": "vip", "template_key": "launch"}, "POST", "/broadcasts",
         {"segmentKey": "vip", "templateKey": "launch"}, {"id": BROADCAST_ID}),
    Case("broadcasts.create", [], SCHEDULED, "POST", "/broadcasts", {
        "segmentKey": "vip", "templateKey": "launch", "topicId": GROUP_ID,
        "from": "hello@example.com", "scheduledAt": "in 1 hour", "send": True,
    }, {"id": BROADCAST_ID}),
    Case("broadcasts.get", [BROADCAST_ID], {}, "GET", f"/broadcasts/{BROADCAST_ID}", None, {
        "id": BROADCAST_ID, "name": "Launch", "status": "NotStarted", "purpose": "Promotional",
        "createdAt": NOW, "updatedAt": NOW,
    }),
    Case("broadcasts.stats", [BROADCAST_ID], {}, "GET", f"/broadcasts/{BROADCAST_ID}/stats", None, {
        "broadcastId": BROADCAST_ID, "totalRecipients": 5, "sent": 5, "delivered": 5, "opened": 0,
        "clicked": 0, "bounced": 0, "complained": 0, "failed": 0, "skipped": 0, "deliveryRate": 1,
        "openRate": 0, "clickRate": 0, "bounceRate": 0, "complaintRate": 0,
    }),
    Case(
        "events.track",
        [],
        {
            "event": "trial.started",
            "profile": {"external_customer_id": "user_42", "properties": {"plan_name": "Pro"}},
            "data": {"seat_count": 3},
            "occurred_at": dt.datetime(2026, 11, 20, 10, tzinfo=dt.timezone.utc),
        },
        "POST",
        "/events",
        {
            "event": "trial.started",
            "profile": {"externalCustomerId": "user_42", "properties": {"plan_name": "Pro"}},
            "data": {"seat_count": 3},
            "occurredAt": "2026-11-20T10:00:00Z",
        },
        TRACKED,
        idempotent=True,
    ),
    Case(
        "events.track_order_transaction",
        [],
        {"request": ORDER},
        "POST",
        "/events/order-transactions",
        ORDER_BODY,
        {**TRACKED, "outcome": "created"},
    ),
    Case(
        "events.track_order_transaction",
        [],
        {"request": {**ORDER, "customer": {"phone": "+37255512345"}}},
        "POST",
        "/events/order-transactions",
        {**ORDER_BODY, "customer": {"phone": "+37255512345"}},
        {**TRACKED, "outcome": "created"},
    ),
    Case(
        "events.track_order_transaction",
        [],
        {"request": REFUND},
        "POST",
        "/events/order-transactions",
        REFUND_BODY,
        {**TRACKED, "outcome": "created"},
    ),
    Case(
        "events.batch_track_order_transactions",
        [],
        {"transactions": [{**ORDER, "historical": True}, REFUND]},
        "POST",
        "/events/order-transactions/batch",
        {"transactions": [{**ORDER_BODY, "historical": True}, REFUND_BODY]},
        BATCH_RESULT,
    ),
    Case(
        "journeys.trigger",
        ["onboarding"],
        {"profile": {"profile_id": PROFILE_ID}, "variables": {"plan_name": "Pro"}},
        "POST",
        "/journeys/onboarding/trigger",
        {"profile": {"profileId": PROFILE_ID}, "variables": {"plan_name": "Pro"}},
        TRIGGERED,
        idempotent=True,
    ),
    Case(
        "journey_enrollments.get",
        [ENROLLMENT_ID],
        {},
        "GET",
        f"/journey-enrollments/{ENROLLMENT_ID}",
        None,
        {
            "enrollmentId": ENROLLMENT_ID,
            "journeyId": PRODUCT_ID,
            "profileId": PROFILE_ID,
            "status": "running",
            "startedAt": NOW,
            "terminalAt": None,
            "error": None,
        },
    ),
    Case(
        "catalog_products.list",
        [],
        {"source": "api", "status": "active", "missing_image": "true", "limit": 50},
        "GET",
        "/catalog-products?limit=50&source=api&status=active&missingImage=true",
        None,
        {
            "success": True,
            "data": [PRODUCT],
            "pagination": {"page": 1, "limit": 50, "totalCount": 1, "totalPages": 1},
        },
    ),
    Case(
        "catalog_products.get",
        [PRODUCT_ID],
        {},
        "GET",
        f"/catalog-products/{PRODUCT_ID}",
        None,
        {"success": True, "data": PRODUCT},
    ),
    Case(
        "catalog_products.upsert",
        ["8812345"],
        {**TOTE, "compare_at_price": None, "tags": ["canvas"]},
        "PUT",
        "/catalog-products/by-external-id/8812345",
        {**TOTE_BODY, "compareAtPrice": None, "tags": ["canvas"]},
        {"success": True, "outcome": "created", "data": PRODUCT},
    ),
    Case(
        "catalog_products.batch_upsert",
        [],
        {"products": [{"external_id": "8812345", **TOTE}]},
        "POST",
        "/catalog-products/batch",
        {"products": [{"externalId": "8812345", **TOTE_BODY}]},
        {
            "success": True,
            "created": 1,
            "updated": 0,
            "results": [{"externalId": "8812345", "id": PRODUCT_ID, "outcome": "created"}],
        },
    ),
    Case(
        "catalog_products.archive",
        ["8812345"],
        {},
        "POST",
        "/catalog-products/by-external-id/8812345/archive",
        None,
        {"success": True, "data": {**PRODUCT, "status": "archived"}},
    ),
    Case(
        "catalog_products.batch_archive",
        [],
        {"external_ids": ["8812345", "2"]},
        "POST",
        "/catalog-products/batch-archive",
        {"externalIds": ["8812345", "2"]},
        {
            "success": True,
            "archived": 1,
            "notFound": 1,
            "results": [
                {"externalId": "8812345", "id": PRODUCT_ID, "outcome": "archived"},
                {"externalId": "2", "id": None, "outcome": "not_found"},
            ],
        },
    ),
    Case(
        "catalog_products.enrich",
        [PRODUCT_ID],
        {},
        "POST",
        f"/catalog-products/{PRODUCT_ID}/enrich",
        None,
        JOB,
    ),
    Case(
        "catalog_products.batch_enrich",
        [],
        {"ids": [PRODUCT_ID]},
        "POST",
        "/catalog-products/enrich",
        {"ids": [PRODUCT_ID]},
        {
            "success": True,
            "requestedCount": 1,
            "acceptedCount": 1,
            "jobs": [{**JOB, "itemId": PRODUCT_ID, "itemType": "catalog_product"}],
        },
    ),
    Case(
        "catalog_products.list_unmatched_order_items",
        [],
        {},
        "GET",
        "/catalog-products/unmatched-order-items",
        None,
        {
            "success": True,
            "data": {
                "countedAt": NOW,
                "periodStart": NOW,
                "periodEnd": NOW,
                "ordersCounted": 120,
                "sources": [
                    {
                        "source": "api",
                        "unmatchedLineItems": 6,
                        "lineItems": 240,
                        "examples": [
                            {
                                "productId": "8812346",
                                "sku": None,
                                "title": "Blue mug",
                                "lineItems": 6,
                                "lastOrderedAt": NOW,
                            }
                        ],
                    }
                ],
            },
        },
    ),
    Case(
        "conversations.list",
        [],
        {
            "status": "needs_reply",
            "spam": "exclude",
            "mailbox_id": MAILBOX_ID,
            "profile_id": PROFILE_ID,
            "search": "order 1042",
            "cursor": "next-page",
            "limit": 50,
        },
        "GET",
        f"/conversations?limit=50&cursor=next-page&mailboxId={MAILBOX_ID}&status=needs_reply"
        f"&spam=exclude&search=order%201042&profileId={PROFILE_ID}",
        None,
        {"data": [CONVERSATION], "nextCursor": None},
    ),
    Case(
        "conversations.get",
        [CONVERSATION_ID],
        {},
        "GET",
        f"/conversations/{CONVERSATION_ID}",
        None,
        {**CONVERSATION, "repliesTo": None, "emails": [], "replies": [REPLY]},
    ),
    Case(
        "conversations.update",
        [CONVERSATION_ID],
        {"status": "done", "spam": False, "read": True},
        "PATCH",
        f"/conversations/{CONVERSATION_ID}",
        {"status": "done", "spam": False, "read": True},
        {**CONVERSATION, "status": "done", "unread": False},
    ),
    Case(
        "conversations.reply",
        [CONVERSATION_ID],
        {"text": "It ships today.", "answers_email_id": RECEIVED_EMAIL_ID},
        "POST",
        f"/conversations/{CONVERSATION_ID}/replies",
        {"text": "It ships today.", "answersEmailId": RECEIVED_EMAIL_ID},
        REPLY,
        idempotent=True,
    ),
]
IDEMPOTENT = [case for case in CASES if case.idempotent]


class Recorder:
    """An httpx handler that answers with canned responses and keeps requests."""

    def __init__(self, *responses: httpx.Response) -> None:
        self.responses = list(responses)
        self.requests: typing.List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.responses.pop(0)


def client(recorder: Recorder) -> SegmentflowClient:
    return SegmentflowClient(
        api_key="sf_test_key",
        httpx_client=httpx.Client(transport=httpx.MockTransport(recorder)),
    )


def operation(segmentflow: typing.Any, name: str) -> typing.Any:
    group, method = name.split(".")
    return getattr(getattr(segmentflow, group), method)


def assert_request(request: httpx.Request, case: Case) -> None:
    expected = httpx.URL(f"{API}{case.path}")
    assert request.method == case.method
    assert request.url.copy_with(query=None) == expected.copy_with(query=None)
    assert dict(request.url.params) == dict(expected.params)
    assert request.headers["x-api-key"] == "sf_test_key"
    assert request.headers["x-segmentflow-sdk"] == f"python/{__version__}"
    assert (json.loads(request.content) if request.content else None) == case.body
    if case.idempotent:
        assert UUID.match(request.headers["idempotency-key"])
    else:
        assert "idempotency-key" not in request.headers


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_sends_the_request_the_api_expects(case: Case) -> None:
    recorder = Recorder(httpx.Response(200, json=case.answer))

    result = operation(client(recorder), case.name)(*case.args, **case.kwargs)

    assert result is not None
    assert len(recorder.requests) == 1
    assert_request(recorder.requests[0], case)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_the_async_client_sends_the_same_request(case: Case) -> None:
    recorder = Recorder(httpx.Response(200, json=case.answer))

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            segmentflow = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http)
            await operation(segmentflow, case.name)(*case.args, **case.kwargs)

    asyncio.run(run())

    assert_request(recorder.requests[0], case)


@pytest.mark.parametrize("case", IDEMPOTENT, ids=lambda case: case.name)
def test_the_callers_idempotency_key_wins(case: Case) -> None:
    recorder = Recorder(*(httpx.Response(202, json=case.answer) for _ in range(2)))

    operation(client(recorder), case.name)(*case.args, **case.kwargs, idempotency_key="trial:user_42")

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            segmentflow = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http)
            await operation(segmentflow, case.name)(
                *case.args, **case.kwargs, idempotency_key="trial:user_42"
            )

    asyncio.run(run())

    keys = [request.headers["idempotency-key"] for request in recorder.requests]
    assert keys == ["trial:user_42", "trial:user_42"]


@pytest.mark.parametrize("case", IDEMPOTENT, ids=lambda case: case.name)
def test_a_retry_keeps_the_key_and_a_new_call_gets_a_new_one(case: Case) -> None:
    recorder = Recorder(
        httpx.Response(500, json={}, headers={"retry-after": "0"}),
        httpx.Response(202, json=case.answer),
        httpx.Response(202, json=case.answer),
    )
    call = operation(client(recorder), case.name)

    call(*case.args, **case.kwargs)
    call(*case.args, **case.kwargs)

    first, retry, second = (request.headers["idempotency-key"] for request in recorder.requests)
    assert retry == first
    assert second != first


def test_a_reply_after_the_customer_wrote_again_raises_conflict_error() -> None:
    refusal = {
        "errorCode": "CONFLICT",
        "message": "The customer has written again.",
        "details": {"reason": "conversation_changed"},
    }
    # Fern's Python client also retries a 409, with the same key.
    recorder = Recorder(*(httpx.Response(409, json=refusal, headers={"retry-after": "0"}) for _ in range(3)))

    with pytest.raises(ConflictError):
        client(recorder).conversations.reply(
            CONVERSATION_ID, text="It ships today.", answers_email_id=RECEIVED_EMAIL_ID
        )

    assert len({request.headers["idempotency-key"] for request in recorder.requests}) == 1


def test_a_product_id_with_reserved_characters_stays_one_path_segment() -> None:
    recorder = Recorder(
        httpx.Response(200, json={"success": True, "outcome": "updated", "data": PRODUCT}),
        httpx.Response(200, json={"success": True, "data": PRODUCT}),
    )
    segmentflow = client(recorder)

    segmentflow.catalog_products.upsert("MUG/1#red ?", **TOTE)
    segmentflow.catalog_products.archive("MUG/1#red ?")

    assert [request.url.raw_path for request in recorder.requests] == [
        b"/api/v1/catalog-products/by-external-id/MUG%2F1%23red%20%3F",
        b"/api/v1/catalog-products/by-external-id/MUG%2F1%23red%20%3F/archive",
    ]


def test_batch_orders_return_typed_accepted_and_rejected_results() -> None:
    recorder = Recorder(httpx.Response(202, json=BATCH_RESULT))

    answer = client(recorder).events.batch_track_order_transactions(
        transactions=typing.cast(typing.Any, [ORDER, REFUND])
    )

    outcomes = [
        result.outcome if result.status == "accepted" else result.code for result in answer.results
    ]
    assert outcomes == ["created", "order_not_found"]
    assert answer.summary.rejected == 1


def test_enriching_without_ai_credits_raises_forbidden() -> None:
    body = {"errorCode": "AI_ALLOWANCE_EXHAUSTED", "message": "No AI Credits left."}
    recorder = Recorder(httpx.Response(403, json=body))

    with pytest.raises(ForbiddenError):
        client(recorder).catalog_products.enrich(PRODUCT_ID)


def test_triggering_an_unknown_journey_raises_not_found() -> None:
    body = {"errorCode": "NOT_FOUND", "message": "Journey not found"}
    recorder = Recorder(httpx.Response(404, json=body))

    with pytest.raises(NotFoundError):
        client(recorder).journeys.trigger(
            "missing", profile=typing.cast(typing.Any, {"profile_id": PROFILE_ID})
        )


def test_broadcast_rejects_sends_with_an_assistant_key() -> None:
    body = {"errorCode": "AI_ASSISTANT_KEY_CANNOT_SEND", "message": "Drafts only."}
    recorder = Recorder(httpx.Response(403, json=body))
    with pytest.raises(ForbiddenError):
        client(recorder).broadcasts.create(**SCHEDULED)
    assert len(recorder.requests) == 1


def test_group_delete_and_broadcast_no_retry() -> None:
    error = {"errorCode": "INTERNAL_SERVER_ERROR", "message": "Failed"}
    recorder = Recorder(httpx.Response(204), httpx.Response(500, json=error),
                        httpx.Response(204), httpx.Response(500, json=error))
    sdk = client(recorder)
    sdk.subscription_groups.delete(GROUP_ID)
    with pytest.raises(InternalServerError):
        sdk.broadcasts.create(segment_key="vip", template_key="launch", request_options={"max_retries": 2})

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            async_sdk = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http)
            await async_sdk.subscription_groups.delete(GROUP_ID)
            with pytest.raises(InternalServerError):
                await async_sdk.broadcasts.create(segment_key="vip", template_key="launch")

    asyncio.run(run())
    assert [(req.method, str(req.url)) for req in recorder.requests] == [
        ("DELETE", f"{API}/subscription-groups/{GROUP_ID}"), ("POST", f"{API}/broadcasts")
    ] * 2


@pytest.mark.parametrize("case", CONTENT_CASES, ids=lambda case: case.name)
def test_content_requests_and_typed_errors(case: Case) -> None:
    """Exercise the sync and async wire format without fabricating large editor responses."""
    recorder = Recorder(*(httpx.Response(403, json={"errorCode": "FORBIDDEN", "message": "Forbidden"}) for _ in range(2)))
    with pytest.raises(ForbiddenError):
        operation(client(recorder), case.name)(*case.args, **case.kwargs)

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            sdk = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http)
            with pytest.raises(ForbiddenError):
                await operation(sdk, case.name)(*case.args, **case.kwargs)

    asyncio.run(run())
    assert len(recorder.requests) == 2
    for request in recorder.requests:
        assert_request(request, case)


def test_privacy_export_reuse_and_not_ready() -> None:
    recorder = Recorder(
        httpx.Response(202, json={"created": False, "request": ACCESS}),
        httpx.Response(409, json={"errorCode": "CONFLICT", "message": "Still running."}),
    )
    privacy = client(recorder).privacy_requests
    export = privacy.create_export(profile_id=PROFILE_ID)
    assert export.created is False
    with pytest.raises(ConflictError):
        privacy.create_download_link(export.request.id)


def test_privacy_mutations_are_not_retried() -> None:
    error = {"errorCode": "INTERNAL_SERVER_ERROR", "message": "Failed"}
    recorder = Recorder(*(httpx.Response(500, json=error) for _ in range(3)))
    sdk = client(recorder)
    with pytest.raises(InternalServerError):
        sdk.profiles.batch_delete(ids=IDS, request_options={"max_retries": 2})
    with pytest.raises(InternalServerError):
        sdk.privacy_requests.with_raw_response.create_export(profile_id=PROFILE_ID, request_options={"max_retries": 2})
    with pytest.raises(InternalServerError):
        sdk.privacy_requests.create_download_link(REQUEST_ID, request_options={"max_retries": 2})
    assert len(recorder.requests) == 3


def test_async_raw_privacy_mutations_are_single_attempt() -> None:
    error = {"errorCode": "INTERNAL_SERVER_ERROR", "message": "Failed"}
    recorder = Recorder(*(httpx.Response(500, json=error) for _ in range(3)))

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            sdk = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http, max_retries=2)
            with pytest.raises(InternalServerError):
                await sdk.profiles.with_raw_response.batch_delete(ids=IDS, mode="erase")
            with pytest.raises(InternalServerError):
                await sdk.privacy_requests.create_export(email="alex@example.com")
            with pytest.raises(InternalServerError):
                await sdk.privacy_requests.with_raw_response.create_download_link(REQUEST_ID)

    asyncio.run(run())
    assert len(recorder.requests) == 3
    assert json.loads(recorder.requests[0].content) == {"ids": IDS, "mode": "erase"}


def test_webhook_delete_and_no_repeated_rotation() -> None:
    error = {"errorCode": "INTERNAL_SERVER_ERROR", "message": "Failed"}
    recorder = Recorder(httpx.Response(204), httpx.Response(500, json=error),
                        httpx.Response(204), httpx.Response(500, json=error))
    hooks = client(recorder).webhook_endpoints
    hooks.delete(ENDPOINT_ID)
    with pytest.raises(InternalServerError):
        hooks.rotate_secret(ENDPOINT_ID, request_options={"max_retries": 2})

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(recorder)) as http:
            endpoints = AsyncSegmentflowClient(api_key="sf_test_key", httpx_client=http).webhook_endpoints
            await endpoints.delete(ENDPOINT_ID)
            with pytest.raises(InternalServerError):
                await endpoints.with_raw_response.rotate_secret(ENDPOINT_ID, request_options={"max_retries": 2})

    asyncio.run(run())
    assert [(req.method, str(req.url)) for req in recorder.requests] == [
        ("DELETE", f"{API}{HOOK}"), ("POST", f"{API}{HOOK}/rotate-secret")
    ] * 2
