from __future__ import annotations

import asyncio
import json
import typing

import httpx
import pytest

from segmentflow import (
    AsyncSegmentflowClient,
    BadRequestError,
    ConflictError,
    CreateTemplatesRequestDefinition,
    SegmentflowClient,
    UploadTemplatesRequestSource,
    __version__,
)

NOT_SELECTABLE: typing.Dict[str, typing.Any] = {"selectable": False, "reasons": ["uploaded_template"]}
# An upload response as the API returns it.
UPLOADED: typing.Dict[str, typing.Any] = {
    "result": "created",
    "template": {
        "id": "018f7a35-6666-7666-8666-666666666666",
        "organizationId": "018f7a35-7777-7777-8777-777777777777",
        "contentRevision": 1,
        "name": "Order shipped",
        "key": "order-shipped",
        "type": "Email",
        "status": "Active",
        "resourceType": "email_template",
        "purpose": "Transactional",
        "templateAuthoring": {
            "version": "template-authoring.v2",
            "mode": "uploaded_html",
            "modeSource": "declared",
            "label": "Uploaded",
            "manualMessageDocument": {**NOT_SELECTABLE, "compatible": False},
            "manualBroadcast": NOT_SELECTABLE,
            "manualNewsletter": NOT_SELECTABLE,
            "automatedEmailSpec": NOT_SELECTABLE,
            "defaultDesign": NOT_SELECTABLE,
        },
        "language": "en-US",
        "createdAt": "2026-12-05T00:00:00.000Z",
        "updatedAt": "2026-12-05T00:00:00.000Z",
    },
    "version": {
        "id": "018f7a35-8888-7888-8888-888888888888",
        "version": 1,
        "contentHash": "4f1c",
        "createdAt": "2026-12-05T00:00:00.000Z",
    },
    "variables": [
        {
            "name": "orderNumber",
            "kind": "text",
            "required": True,
            "fallback": None,
            "sample": "1042",
            "sensitive": False,
        },
        {
            "name": "trackingUrl",
            "kind": "url",
            "required": False,
            "fallback": "https://acme.example/orders",
            "sample": None,
            "sensitive": True,
        },
    ],
}
HTML = '<p>Order {{data.orderNumber}} is on its way.</p><a href="{{data.trackingUrl}}">Track it</a>'
UPLOAD_URL = "https://api.segmentflow.ai/api/v1/templates/key/order-shipped/upload"


class Recorder:
    """An httpx transport that answers with canned responses and keeps requests."""

    def __init__(self, *responses: httpx.Response) -> None:
        self.responses = list(responses)
        self.requests: typing.List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.responses.pop(0)

    def body(self, index: int) -> typing.Any:
        return json.loads(self.requests[index].content)


def uploaded(status: int = 201, body: typing.Any = None) -> httpx.Response:
    return httpx.Response(status, json=UPLOADED if body is None else body)


def client(recorder: Recorder, **kwargs: typing.Any) -> SegmentflowClient:
    return SegmentflowClient(
        api_key="sf_test_key",
        httpx_client=httpx.Client(transport=httpx.MockTransport(recorder)),
        **kwargs,
    )


def test_upload_puts_the_html_variables_and_the_sdk_as_source() -> None:
    recorder = Recorder(uploaded())

    result = client(recorder).templates.upload(
        "order-shipped",
        name="Order shipped",
        purpose="Transactional",
        subject="Order {{data.orderNumber}} is on its way",
        html=HTML,
        variables={
            "orderNumber": {"sample": "1042"},
            "trackingUrl": {"fallback": "https://acme.example/orders", "sensitive": True},
        },
        file_name="templates/order_shipped.html",
    )

    request = recorder.requests[0]
    assert request.method == "PUT"
    assert str(request.url) == UPLOAD_URL
    assert request.headers["x-api-key"] == "sf_test_key"
    assert recorder.body(0) == {
        "name": "Order shipped",
        "purpose": "Transactional",
        "subject": "Order {{data.orderNumber}} is on its way",
        "html": HTML,
        "variables": {
            "orderNumber": {"sample": "1042"},
            "trackingUrl": {"fallback": "https://acme.example/orders", "sensitive": True},
        },
        "source": {
            "renderer": "html",
            "sdkName": "segmentflow-python",
            "sdkVersion": __version__,
            "fileName": "templates/order_shipped.html",
        },
    }
    assert result.result == "created"
    assert result.version.version == 1
    assert [variable.name for variable in result.variables] == ["orderNumber", "trackingUrl"]
    assert result.variables[1].kind == "url"


def test_upload_sends_optional_fields_only_when_set() -> None:
    recorder = Recorder(uploaded(200, {**UPLOADED, "result": "unchanged"}))

    result = client(recorder).templates.upload(
        "order-shipped",
        name="Order shipped",
        purpose="Transactional",
        subject="Your order",
        html="<p>Your order is on its way.</p>",
        language="de-DE",
        text="Your order is on its way.",
    )

    body = recorder.body(0)
    assert body["language"] == "de-DE"
    assert body["text"] == "Your order is on its way."
    assert "variables" not in body
    assert body["source"] == {"renderer": "html", "sdkName": "segmentflow-python", "sdkVersion": __version__}
    assert result.result == "unchanged"


def test_upload_keeps_a_source_the_caller_passes() -> None:
    recorder = Recorder(uploaded())

    client(recorder).templates.upload(
        "order-shipped",
        name="Order shipped",
        purpose="Transactional",
        subject="Your order",
        html="<p>Hi</p>",
        source=UploadTemplatesRequestSource(renderer="html", sdk_name="acme-mailer", sdk_version="2.1.0"),
    )

    assert recorder.body(0)["source"] == {"renderer": "html", "sdkName": "acme-mailer", "sdkVersion": "2.1.0"}


def test_upload_raises_a_typed_error_for_a_key_of_a_template_made_in_segmentflow() -> None:
    recorder = Recorder(
        httpx.Response(
            409,
            json={"errorCode": "TEMPLATE_KEY_IN_USE", "message": "That key belongs to a template made in Segmentflow."},
        )
    )

    with pytest.raises(ConflictError) as raised:
        client(recorder, max_retries=0).templates.upload(
            "order-shipped", name="Order shipped", purpose="Transactional", subject="Hi", html="<p>Hi</p>"
        )
    assert raised.value.status_code == 409


def test_upload_raises_a_typed_error_listing_the_problems() -> None:
    problems = {
        "errorCode": "VALIDATION_ERROR",
        "message": "The upload has a problem.",
        "details": {
            "issues": [
                {
                    "path": "html",
                    "code": "broken_placeholder",
                    "message": 'The HTML has "{{DATA.NAME}}".',
                    "found": "{{DATA.NAME}}",
                }
            ]
        },
    }
    recorder = Recorder(httpx.Response(400, json=problems))

    with pytest.raises(BadRequestError) as raised:
        client(recorder).templates.upload(
            "order-shipped", name="Order shipped", purpose="Transactional", subject="Hi", html="<p>{{DATA.NAME}}</p>"
        )
    assert raised.value.status_code == 400
    assert "{{DATA.NAME}}" in json.dumps(raised.value.body, default=str)


@pytest.mark.parametrize("purpose", ["Promotional", "Newsletter"])
def test_upload_takes_a_marketing_purpose_and_sensitive_variables(purpose: str) -> None:
    recorder = Recorder(uploaded(body={**UPLOADED, "template": {**UPLOADED["template"], "purpose": purpose}}))

    result = client(recorder).templates.upload(
        "order-shipped",
        name="Spring sale",
        purpose=purpose,
        subject="Spring sale",
        html='<a href="{{data.offerUrl}}">Shop</a>',
        variables={"offerUrl": {"sensitive": True}},
    )

    assert result.template.purpose == purpose
    assert recorder.body(0)["purpose"] == purpose
    assert recorder.body(0)["variables"] == {"offerUrl": {"sensitive": True}}


def test_get_by_key_reads_an_uploaded_templates_upload_block() -> None:
    upload = {
        "currentVersion": 2,
        "variables": UPLOADED["variables"],
        "source": {
            "renderer": "html",
            "rendererVersion": None,
            "sdkName": "segmentflow-python",
            "sdkVersion": __version__,
            "fileName": "templates/order_shipped.html",
        },
        "uploadedAt": "2026-12-05T00:00:00.000Z",
        "uploadedBy": {"apiKey": {"id": "018f7a35-9999-7999-8999-999999999999", "name": "Deploys"}, "member": None},
    }
    recorder = Recorder(httpx.Response(200, json={**UPLOADED["template"], "upload": upload}))

    template = client(recorder).templates.get_by_key("order-shipped")

    assert template.upload is not None
    assert template.upload.current_version == 2
    assert template.upload.uploaded_by.api_key is not None
    assert template.upload.uploaded_by.api_key.name == "Deploys"
    assert template.upload.uploaded_by.member is None


def test_the_async_client_uploads_a_template() -> None:
    recorder = Recorder(uploaded())

    async def upload() -> str:
        segmentflow = AsyncSegmentflowClient(
            api_key="sf_test_key",
            httpx_client=httpx.AsyncClient(transport=httpx.MockTransport(recorder)),
        )
        result = await segmentflow.templates.upload(
            "order-shipped",
            name="Order shipped",
            purpose="Transactional",
            subject="Order {{data.orderNumber}}",
            html=HTML,
            variables={"orderNumber": {"sample": "1042"}},
            file_name="templates/order_shipped.html",
        )
        return result.result

    assert asyncio.run(upload()) == "created"
    assert str(recorder.requests[0].url) == UPLOAD_URL
    assert recorder.body(0)["source"] == {
        "renderer": "html",
        "sdkName": "segmentflow-python",
        "sdkVersion": __version__,
        "fileName": "templates/order_shipped.html",
    }
    assert recorder.body(0)["variables"] == {"orderNumber": {"sample": "1042"}}


def test_editable_template_crud_preserves_brand_and_personalization() -> None:
    definition: typing.Dict[str, typing.Any] = {
        "type": "Email", "emailContentsType": "Code", "codeFormat": "json",
        "purpose": "Promotional", "authoringMode": "manual_message_document",
        "subject": "Your service", "from": "service@example.com",
        "body": {"specVersion": "email-spec.v4", "root": "root", "elements": {
            "root": {"type": "editor_body", "props": {"document": {"$state": "/message/document"}}},
        }},
        "defaultBody": {"type": "doc", "content": [{"type": "paragraph", "content": [{
            "type": "personalization", "attrs": {"usage": {"$personalization": {
                "source": "profile", "ref": "/profile/properties/vehicleModel",
                "valueType": "string", "label": "Vehicle model", "fallback": "your vehicle",
            }}},
        }]}]},
    }
    selectable = {"selectable": True, "reasons": []}
    template = {
        **UPLOADED["template"], "name": "Service", "key": "service", "brandKitId": "east",
        "purpose": "Promotional", "definition": definition,
        "templateAuthoring": {
            **UPLOADED["template"]["templateAuthoring"], "mode": "manual_message_document",
            "label": "Manual editor", "manualMessageDocument": {"compatible": True, "reasons": []},
            "manualBroadcast": selectable, "manualNewsletter": selectable,
        },
    }
    revised = {**template, "revision": 2, "contentRevision": 2, "name": "Follow up"}
    recorder = Recorder(
        uploaded(200, template), uploaded(200, template), uploaded(200, revised), uploaded(200, revised),
        uploaded(409, {"errorCode": "STALE_REVISION", "message": "Reload"}),
        uploaded(409, {"errorCode": "TEMPLATE_IN_USE", "message": "In use"}),
        httpx.Response(204),
    )
    templates = client(recorder, max_retries=0).templates
    created = templates.create(
        name="Service", key="service", brand_kit_id="east", type="Email", purpose="Promotional",
        definition=CreateTemplatesRequestDefinition(**definition),
    )
    saved = templates.get_by_key("service")
    assert created.id == saved.id
    updated = templates.update(saved.id, name="Follow up", expected_revision=saved.content_revision, save_id="a")
    assert updated.revision == 2
    current = templates.get(saved.id)
    assert current.brand_kit_id == "east" and current.name == "Follow up"
    assert current.definition and current.definition.default_body
    assert current.definition.default_body.content == definition["defaultBody"]["content"]
    with pytest.raises(ConflictError) as stale:
        templates.update(saved.id, expected_revision=1, save_id="b", name="Stale")
    assert stale.value.body["errorCode"] == "STALE_REVISION"
    with pytest.raises(ConflictError) as in_use:
        templates.delete(saved.id)
    assert in_use.value.body["errorCode"] == "TEMPLATE_IN_USE"
    templates.delete("unused")
    path = f"/api/v1/templates/{saved.id}"
    assert [f"{r.method} {r.url.path}" for r in recorder.requests] == [
        "POST /api/v1/templates", "GET /api/v1/templates/key/service",
        f"PUT {path}", f"GET {path}", f"PUT {path}", f"DELETE {path}", "DELETE /api/v1/templates/unused",
    ]
    assert recorder.body(0) == {
        "name": "Service", "key": "service", "brandKitId": "east", "type": "Email",
        "purpose": "Promotional", "definition": definition,
    }
    assert recorder.body(2) == {"expectedRevision": 1, "saveId": "a", "name": "Follow up"}
