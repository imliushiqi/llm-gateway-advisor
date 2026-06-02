from __future__ import annotations

from fastapi.testclient import TestClient

from llm_gateway_advisor.adapters.base import (
    AdapterCapabilities,
    AdapterContentBlock,
    AdapterMessageRequest,
    AdapterMessageResponse,
    AdapterUsage,
    ProviderAdapter,
)
from llm_gateway_advisor.app import create_app


class ProbeNonStreamingAdapter(ProviderAdapter):
    def __init__(self) -> None:
        self.complete_calls: list[AdapterMessageRequest] = []
        self.stream_calls = 0

    async def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            supports_non_streaming_messages=True,
            supports_streaming_messages=True,
            supports_tool_use_blocks=True,
            supports_usage_metadata=True,
            supports_error_normalization=True,
            provider_family="probe",
        )

    async def complete(self, request: AdapterMessageRequest) -> AdapterMessageResponse:
        self.complete_calls.append(request)
        return AdapterMessageResponse(
            message_id="msg_phase01_boundary",
            role="assistant",
            content_blocks=[
                AdapterContentBlock(
                    type="text",
                    text="The gateway coordinates executor and advisor model calls behind an Anthropic-compatible local API.",
                )
            ],
            stop_reason="end_turn",
            stop_sequence=None,
            usage=AdapterUsage(input_tokens=4, output_tokens=6),
        )

    def stream(self, request: AdapterMessageRequest):
        del request
        self.stream_calls += 1
        raise AssertionError("historical Phase 01 non-streaming path must not call adapter.stream()")

    def extract_usage(self, raw: object) -> AdapterUsage:
        del raw
        return AdapterUsage()

    def normalize_error(self, error: Exception | object):
        raise AssertionError(f"unexpected normalize_error call: {error!r}")


def test_phase01_non_streaming_boundary_uses_complete_not_stream(settings, success_fixture: dict) -> None:
    adapter = ProbeNonStreamingAdapter()
    app = create_app(settings=settings, adapters={"fake": adapter})
    client = TestClient(app)

    response = client.post("/v1/messages", json=success_fixture["input"]["body"])

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert adapter.stream_calls == 0
    assert len(adapter.complete_calls) == 1

    body = response.json()
    assert body["type"] == "message"
    assert body["role"] == "assistant"
    assert body["model"] == "glm51-with-gpt55-advisor"
    assert body["content"][0]["type"] == "text"

    request = adapter.complete_calls[0]
    assert request.client_model_alias == "glm51-with-gpt55-advisor"
    assert request.provider_model == "fake-executor-model"
    assert request.stream is False
    assert request.max_tokens == success_fixture["input"]["body"]["max_tokens"]
    assert request.messages == success_fixture["input"]["body"]["messages"]
    assert request.system == success_fixture["input"]["body"].get("system")
    assert request.metadata == {}
