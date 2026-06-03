from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterStreamEvent,
    AdapterUsage,
)
from llm_gateway_advisor.app import create_app
from llm_gateway_advisor.config.settings import ProviderEndpoint, RouteConfig, Settings

ERROR_FIELDS = {"type", "error"}
TARGET_OVERRIDE_FIELDS = ("provider", "base_url", "provider_model", "route_target", "upstream_model")


class RecordingBoundaryAdapter:
    def __init__(self) -> None:
        self.complete_requests: list[AdapterMessageRequest] = []
        self.stream_requests: list[AdapterMessageRequest] = []

    @property
    def call_count(self) -> int:
        return len(self.complete_requests) + len(self.stream_requests)

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=True,
            supports_tool_use_blocks=True,
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family="fake",
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        self.complete_requests.append(request)
        return AdapterMessageResponse(
            message_id="msg_boundary",
            role="assistant",
            content_blocks=[AdapterContentBlock(type="text", text="ok")],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(input_tokens=1, output_tokens=1),
        )

    async def stream(self, request: AdapterMessageRequest) -> AsyncIterator[AdapterStreamEvent]:
        self.stream_requests.append(request)
        yield AdapterStreamEvent(event_type="message_start", message_id="msg_boundary")
        yield AdapterStreamEvent(
            event_type="content_block_delta",
            message_id="msg_boundary",
            block_index=0,
            delta={"text": "ok"},
        )
        yield AdapterStreamEvent(event_type="message_stop", message_id="msg_boundary", stop_reason="end_turn")

    def extract_usage(self, raw: object) -> AdapterUsage:
        return AdapterUsage()

    def normalize_error(self, error: Exception | object):  # pragma: no cover - not exercised here
        raise AssertionError("boundary tests should not normalize provider errors")


def assert_error_envelope(body: dict[str, Any], expected_type: str) -> None:
    assert ERROR_FIELDS <= set(body)
    assert body["type"] == "error"
    assert body["error"]["type"] == expected_type
    assert body["error"]["message"]


def _settings_with_allowlist(allowlist: list[str]) -> Settings:
    return Settings(
        ingress={"auth_header_allowlist": allowlist},
        routes={
            "glm51-with-gpt55-advisor": RouteConfig(
                executor=ProviderEndpoint(provider="fake", model="static-executor-model"),
                advisor=ProviderEndpoint(provider="fake", model="static-advisor-model"),
            )
        },
        providers={"fake": {"enabled": True, "adapter": "fake"}},
        gateway_token=None,
    )


def _client(adapter: RecordingBoundaryAdapter, *, allowlist: list[str]) -> TestClient:
    app = create_app(settings=_settings_with_allowlist(allowlist), adapters={"fake": adapter})
    return TestClient(app)


def _payload(success_fixture: dict[str, Any], *, stream: bool = False, **extra_fields: object) -> dict[str, Any]:
    return success_fixture["input"]["body"] | {"stream": stream} | extra_fields


def _sensitive_headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer client-token",
        "Anthropic-Version": "2023-06-01",
        "X-Api-Key": "sk-client-secret",
        "Cookie": "session=secret",
        "X-Provider-Base-Url": "https://evil.example",
        "X-Provider-Model": "evil-model",
    }


def test_allowlisted_headers_only_cross_non_streaming_adapter_boundary(success_fixture: dict[str, Any]) -> None:
    adapter = RecordingBoundaryAdapter()
    client = _client(adapter, allowlist=["authorization", "anthropic-version"])

    response = client.post("/v1/messages", json=_payload(success_fixture), headers=_sensitive_headers())

    assert response.status_code == 200
    assert len(adapter.complete_requests) == 1
    forwarded_headers = adapter.complete_requests[0].forwarded_headers
    assert forwarded_headers == {
        "authorization": "Bearer client-token",
        "anthropic-version": "2023-06-01",
    }
    assert "x-api-key" not in forwarded_headers
    assert "cookie" not in forwarded_headers
    assert "x-provider-base-url" not in forwarded_headers
    assert "x-provider-model" not in forwarded_headers


def test_allowlisted_headers_only_cross_streaming_adapter_boundary(success_fixture: dict[str, Any]) -> None:
    adapter = RecordingBoundaryAdapter()
    client = _client(adapter, allowlist=["authorization", "anthropic-version"])

    response = client.post("/v1/messages", json=_payload(success_fixture, stream=True), headers=_sensitive_headers())

    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert len(adapter.stream_requests) == 1
    forwarded_headers = adapter.stream_requests[0].forwarded_headers
    assert forwarded_headers == {
        "authorization": "Bearer client-token",
        "anthropic-version": "2023-06-01",
    }
    assert "x-api-key" not in forwarded_headers
    assert "cookie" not in forwarded_headers
    assert "x-provider-base-url" not in forwarded_headers
    assert "x-provider-model" not in forwarded_headers


def test_absent_allowlist_prevents_header_forwarding_on_both_provider_paths(success_fixture: dict[str, Any]) -> None:
    adapter = RecordingBoundaryAdapter()
    client = _client(adapter, allowlist=[])

    non_stream = client.post("/v1/messages", json=_payload(success_fixture), headers=_sensitive_headers())
    stream = client.post("/v1/messages", json=_payload(success_fixture, stream=True), headers=_sensitive_headers())

    assert non_stream.status_code == 200
    assert stream.status_code == 200
    assert adapter.complete_requests[0].forwarded_headers == {}
    assert adapter.stream_requests[0].forwarded_headers == {}


def test_request_time_target_override_fields_rejected_before_non_streaming_adapter_complete(
    success_fixture: dict[str, Any],
) -> None:
    for field in TARGET_OVERRIDE_FIELDS:
        adapter = RecordingBoundaryAdapter()
        client = _client(adapter, allowlist=["authorization"])

        response = client.post("/v1/messages", json=_payload(success_fixture, **{field: "evil-target"}))

        assert response.status_code == 400
        assert_error_envelope(response.json(), "invalid_request_error")
        assert adapter.call_count == 0


def test_request_time_target_override_fields_rejected_before_streaming_adapter_request(
    success_fixture: dict[str, Any],
) -> None:
    for field in TARGET_OVERRIDE_FIELDS:
        adapter = RecordingBoundaryAdapter()
        client = _client(adapter, allowlist=["authorization"])

        response = client.post("/v1/messages", json=_payload(success_fixture, stream=True, **{field: "evil-target"}))

        assert response.status_code == 400
        assert_error_envelope(response.json(), "invalid_request_error")
        assert adapter.call_count == 0
